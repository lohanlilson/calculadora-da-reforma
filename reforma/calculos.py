"""Montagem das requisições e leitura das respostas das calculadoras oficiais (sem interface)."""
import datetime as dt
import re
import uuid
from decimal import Decimal, InvalidOperation

ESTADOS = {
    "CALCULADO": "Calculado",
    "CALCULO_SIMULADO": "Simulado",
    "INCONSISTENCIA_ENTRADA": "Erro nos dados",
    "NAO_IMPLEMENTADO": "Ainda não suportado",
    "FALHA_TECNICA": "Falha técnica",
    "NAO_CALCULADO": "Não calculado",
}
ESTADOS_OK = {"CALCULADO", "CALCULO_SIMULADO"}


def so_digitos(s):
    return re.sub(r"\D", "", str(s or ""))


def dec(v):
    """Converte texto brasileiro ou americano em Decimal ('1.234,56', '1234.56', 1234.5)."""
    if v is None or v == "":
        return None
    if isinstance(v, (int, float, Decimal)):
        return Decimal(str(v))
    s = str(v).strip().replace("R$", "").replace("%", "").replace(" ", "")
    if not s:
        return None
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    try:
        return Decimal(s)
    except InvalidOperation:
        raise ValueError(f"Número inválido: {v}")


def br(v, casas=2):
    """Formata número no padrão brasileiro."""
    if v is None or v == "":
        return ""
    try:
        d = Decimal(str(v))
    except InvalidOperation:
        return str(v)
    s = f"{d:,.{casas}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def tipo_codigo(cod):
    """'ncm' (8 dígitos), 'nbs' (9 dígitos) ou None."""
    d = so_digitos(cod)
    return {8: "ncm", 9: "nbs"}.get(len(d))


def g(d, *chaves, padrao=None):
    for c in chaves:
        if not isinstance(d, dict):
            return padrao
        d = d.get(c)
        if d is None:
            return padrao
    return d


# ============================================================ Regime regular
def requisicao_regime(data, uf, municipio, itens, aliquotas=None):
    """itens: dicts com codigo, cclasstrib, base, qtd, unid. aliquotas: (cbs, ibs_uf, ibs_mun) a partir de 2027."""
    if isinstance(data, dt.date) and not isinstance(data, dt.datetime):
        data = dt.datetime(data.year, data.month, data.day, 12, 0)
    corpo = {"id": uuid.uuid4().hex, "versao": "1.0.0",
             "dhFatoGerador": data.strftime("%Y-%m-%dT%H:%M:%S-03:00"),
             "municipio": int(municipio), "uf": uf, "itens": []}
    for n, it in enumerate(itens, 1):
        cct = so_digitos(it.get("cclasstrib"))
        if len(cct) != 6:
            raise ValueError(f"Item {n}: informe a classificação tributária (cClassTrib, 6 dígitos).")
        base = dec(it.get("base"))
        if base is None:
            raise ValueError(f"Item {n}: informe a base de cálculo.")
        item = {"numero": n, "cst": cct[:3], "cClassTrib": cct, "baseCalculo": float(base)}
        cod = so_digitos(it.get("codigo"))
        tc = tipo_codigo(cod)
        if cod and not tc:
            raise ValueError(f"Item {n}: código {it.get('codigo')} não é NCM (8 dígitos) nem NBS (9 dígitos).")
        if tc:
            item[tc] = cod
        q = dec(it.get("qtd"))
        if q is not None:
            item["quantidade"] = float(q)
            item["unidade"] = (it.get("unid") or "UN").strip().upper()[:6]
        if aliquotas:
            cbs, ibu, ibm = aliquotas
            item["aliquotasNominais"] = {"cbs": float(cbs), "ibsEstadual": float(ibu), "ibsMunicipal": float(ibm)}
        corpo["itens"].append(item)
    if not corpo["itens"]:
        raise ValueError("Inclua pelo menos um item.")
    return corpo


def _grupo(grupo, chave_p, chave_v):
    if not isinstance(grupo, dict):
        return None, None, None
    nominal = grupo.get(chave_p)
    efet = g(grupo, "gRed", "pAliqEfet", padrao=nominal)
    return efet, g(grupo, "gRed", "pRedAliq"), grupo.get(chave_v)


COLUNAS_REGIME = ["Item", "Situação", "Código", "cClassTrib", "Base (R$)", "Redução %",
                  "CBS %", "CBS (R$)", "IBS UF %", "IBS UF (R$)", "IBS Mun %", "IBS Mun (R$)",
                  "IBS (R$)", "IS (R$)", "Total CBS+IBS+IS (R$)", "Observação"]


def linhas_regime(resposta, itens):
    """Transforma a resposta da observabilidade em linhas (listas) + detalhes por item + totais."""
    linhas, detalhes = [], []
    for obj in resposta.get("objetos", []):
        n = obj.get("nObj")
        it = itens[n - 1] if n and n - 1 < len(itens) else {}
        estado = obj.get("estadoItem", "")
        tc = obj.get("tribCalc") or {}
        ibscbs = tc.get("IBSCBS") or {}
        grp = ibscbs.get("gIBSCBS") or {}
        uf_p, red_uf, uf_v = _grupo(grp.get("gIBSUF"), "pIBSUF", "vIBSUF")
        mu_p, red_mu, mu_v = _grupo(grp.get("gIBSMun"), "pIBSMun", "vIBSMun")
        cb_p, red_cb, cb_v = _grupo(grp.get("gCBS"), "pCBS", "vCBS")
        v_is = g(tc, "IS", "vIS")
        red = red_cb or red_uf or red_mu
        total = None
        if estado in ESTADOS_OK:
            total = sum((dec(x) or Decimal(0)) for x in (cb_v, grp.get("vIBS"), v_is))
        erros = obj.get("erros") or []
        obs = "; ".join(f"{e.get('code', '')} {e.get('detail') or e.get('title', '')}".strip() for e in erros)
        linhas.append([n, ESTADOS.get(estado, estado), it.get("codigo", ""), ibscbs.get("cClassTrib") or
                       so_digitos(it.get("cclasstrib")), grp.get("vBC") or it.get("base"), red,
                       cb_p, cb_v, uf_p, uf_v, mu_p, mu_v, grp.get("vIBS"), v_is, total, obs])
        mem = g(ibscbs, "memoriaCalculo") or {}
        partes = []
        for rot, k in (("CBS", "cbs"), ("IBS estadual", "ibsUF"), ("IBS municipal", "ibsMun")):
            if mem.get(k):
                partes.append(f"<b>{rot}:</b> {mem[k]}")
        if g(tc, "IS", "memoriaCalculo"):
            m = g(tc, "IS", "memoriaCalculo")
            partes.append(f"<b>Imposto Seletivo:</b> {m if isinstance(m, str) else m}")
        for e in erros:
            partes.append(f"<b>{e.get('code', '')} — {e.get('title', '')}</b><br>{e.get('detail', '')}")
        detalhes.append("<br><br>".join(partes) or "Sem memória de cálculo.")
    tot = g(resposta, "total", "tribCalc", "IBSCBSTot") or {}
    totais = {
        "Base CBS/IBS": tot.get("vBCIBSCBS"),
        "CBS": g(tot, "gCBS", "vCBS"),
        "IBS UF": g(tot, "gIBS", "gIBSUF", "vIBSUF"),
        "IBS Mun": g(tot, "gIBS", "gIBSMun", "vIBSMun"),
        "IBS": g(tot, "gIBS", "vIBS"),
        "IS": g(resposta, "total", "tribCalc", "ISTot", "vIS"),
    }
    soma = sum((dec(totais[k]) or Decimal(0)) for k in ("CBS", "IBS", "IS"))
    totais["Total"] = str(soma)
    return linhas, detalhes, totais


# ============================================================ Simples Nacional
def requisicao_simples(data, tpdoc, crt, itens):
    """itens: dicts com atividade, cclasstrib, codigo, base, vis, pcbs, pibs."""
    if isinstance(data, dt.datetime):
        data = data.date()
    corpo = {"id": uuid.uuid4().hex, "versao": "2.0.0", "data": data.isoformat(), "tpDoc": str(tpdoc),
             "CRT": str(crt), "itens": []}
    for n, it in enumerate(itens, 1):
        cct = so_digitos(it.get("cclasstrib"))
        if len(cct) != 6:
            raise ValueError(f"Item {n}: informe a classificação tributária (cClassTrib, 6 dígitos).")
        base = dec(it.get("base"))
        if base is None:
            raise ValueError(f"Item {n}: informe a base de cálculo (receita do item).")
        item = {"numero": n, "cClassTrib": cct, "baseCalculo": f"{base:.2f}",
                "valorImpostoSeletivo": f"{(dec(it.get('vis')) or Decimal(0)):.2f}"}
        at = so_digitos(it.get("atividade"))
        if at:
            item["cAtivSN"] = at.zfill(2)[:2]
        cod = so_digitos(it.get("codigo"))
        tc = tipo_codigo(cod)
        if cod and not tc:
            raise ValueError(f"Item {n}: código {it.get('codigo')} não é NCM (8 dígitos) nem NBS (9 dígitos).")
        if tc:
            item[tc] = cod
        for campo, k in (("pCBSSN", "pcbs"), ("pIBSSN", "pibs")):
            v = dec(it.get(k))
            if v is not None:
                item[campo] = format(v.normalize(), "f")
        corpo["itens"].append(item)
    if not corpo["itens"]:
        raise ValueError("Inclua pelo menos um item.")
    return corpo


COLUNAS_SIMPLES = ["Item", "Situação", "Atividade", "cClassTrib", "Receita bruta (R$)", "Tipo de receita",
                   "CBS %", "CBS (R$)", "IBS %", "IBS (R$)", "IS (R$)", "Total do item (R$)", "Observação"]


def linhas_simples(resposta, itens):
    linhas, detalhes = [], []
    for obj in resposta.get("objetos", []):
        n = obj.get("nObj")
        it = itens[n - 1] if n and n - 1 < len(itens) else {}
        estado = obj.get("estadoItem", "")
        t = obj.get("tribCalc") or {}
        erros = obj.get("erros") or []
        motivos = obj.get("motivos") or obj.get("motivoEstado") or []
        if isinstance(motivos, dict):
            motivos = [motivos]
        obs = "; ".join(f"{e.get('code', '')} {e.get('detail') or e.get('title', '')}".strip() for e in erros)
        if not obs and motivos:
            obs = "; ".join(str(m.get("descricao") or m.get("detail") or m) for m in motivos if m)
        linhas.append([n, ESTADOS.get(estado, estado), so_digitos(it.get("atividade")).zfill(2) if
                       it.get("atividade") else "", so_digitos(it.get("cclasstrib")), t.get("vRBSNitem"),
                       t.get("tpRBSNDescricao"), t.get("pCBSSN"), t.get("vCBSSN"), t.get("pIBSSN"),
                       t.get("vIBSSN"), g(t, "IS", "valor"), t.get("totalItem"), obs])
        mem = t.get("memoriaCalculo") or {}
        partes = [f"<b>{r}:</b> {mem[k]}" for r, k in (("CBS", "cbs"), ("IBS", "ibs")) if mem.get(k)]
        for e in erros:
            partes.append(f"<b>{e.get('code', '')} — {e.get('title', '')}</b><br>{e.get('detail', '')}")
        if not partes and obs:
            partes.append(obs)
        detalhes.append("<br><br>".join(partes) or "Sem memória de cálculo.")
    tot = resposta.get("total") or {}
    totais = {"Receita bruta": tot.get("vRBSNtot"), "CBS": tot.get("vCBSSNtot"), "IBS": tot.get("vIBSSNtot"),
              "IS": tot.get("totalIs"), "Total": tot.get("totalTributos")}
    return linhas, detalhes, totais


# ============================================================ alíquotas nominais sugeridas
def aliquotas_sugeridas(ano):
    """Valores de partida (pontos percentuais) para a simulação; o contador deve conferir os vigentes.
    2027–2028: CBS cheia de referência e IBS de teste (0,05 + 0,05), como nos exemplos oficiais."""
    if ano <= 2026:
        return None
    return (Decimal("8.8"), Decimal("0.05"), Decimal("0.05"))
