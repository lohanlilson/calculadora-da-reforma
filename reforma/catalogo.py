"""Catálogo de produtos (NCM) e serviços (NBS) lido direto do banco oficial da calculadora (somente leitura).

Serve para buscar pelo nome (com a hierarquia completa, não só o "Outras" do último nível) e para sugerir as
classificações tributárias com tratamento diferenciado previstas para cada NCM/NBS.
"""
import datetime as dt
import os
import re
import sqlite3
import threading

from . import pasta_motores

_lock = threading.Lock()
_cache = {}


def _con():
    caminho = os.path.join(pasta_motores(), "calculadora", "db", "calculadora-pro.db")
    uri = "file:" + caminho.replace("\\", "/") + "?mode=ro&immutable=1"
    return sqlite3.connect(uri, uri=True, check_same_thread=False)


def _limpa(t):
    t = re.sub(r"<[^>]+>", "", t or "")
    t = re.sub(r"^[\s\-–]+", "", t).strip().rstrip(":").strip()
    return t


def _vigente(ini, fim, d):
    return (ini or "0000") <= d and (fim is None or fim >= d)


def fmt_ncm(c):
    return f"{c[:4]}.{c[4:6]}.{c[6:]}" if len(c) == 8 else c


def fmt_nbs(c):
    return f"{c[0]}.{c[1:5]}.{c[5:7]}.{c[7:]}" if len(c) == 9 else c


def _encurta(t, n):
    return t if len(t) <= n else t[: n - 1].rstrip(" ,;") + "…"


def produtos(data=None):
    """Lista de dicts {codigo, tipo ('ncm'|'nbs'), rotulo, descricao} vigentes na data."""
    d = (data or dt.date.today()).isoformat()
    with _lock:
        if d in _cache:
            return _cache[d]
    con = _con()
    out = []
    try:
        ncm = {c: (_limpa(x), i, f) for c, x, i, f in con.execute(
            "select NCM_CD, NCM_DESCRICAO, NCM_INICIO_VIGENCIA, NCM_FIM_VIGENCIA from NCM")
            if _vigente(i, f, d)}
        for c, (desc, _, _) in ncm.items():
            if len(c) != 8:
                continue
            partes = []
            for n in (4, 6, 7):
                p = ncm.get(c[:n])
                if p and p[0] and not re.match(r"(?i)^outr[oa]s?$", p[0]):
                    partes.append(p[0])
            nivel = partes[1:] if len(partes) > 1 else partes
            seq = []
            for t in nivel + [desc]:
                if t and t not in seq:
                    seq.append(t)
            texto = " › ".join(_encurta(t, 90 if i == 0 else 80) for i, t in enumerate(seq))
            out.append({"codigo": c, "tipo": "ncm", "descricao": texto,
                        "rotulo": f"{fmt_ncm(c)} — {texto}  (produto)"})
        nbs = {c: _limpa(x) for c, x, _, i, f in con.execute(
            "select NBS_CD, NBS_DESCRICAO, NBS_LC_116, NBS_INICIO_VIGENCIA, NBS_FIM_VIGENCIA from NBS")
            if _vigente(i, f, d)}
        for c, desc in nbs.items():
            if len(c) != 9:
                continue
            out.append({"codigo": c, "tipo": "nbs", "descricao": desc,
                        "rotulo": f"{fmt_nbs(c)} — {_encurta(desc, 150)}  (serviço)"})
    finally:
        con.close()
    out.sort(key=lambda x: (x["tipo"] != "ncm", x["codigo"]))
    with _lock:
        _cache[d] = out
    return out


def descricao(codigo, data=None):
    for p in produtos(data):
        if p["codigo"] == codigo:
            return p["descricao"]
    return ""


def sugestoes(codigo, data=None):
    """Classificações (cClassTrib) com tratamento diferenciado previstas para o NCM/NBS na data."""
    codigo = re.sub(r"\D", "", codigo or "")
    d = (data or dt.date.today()).isoformat()
    if len(codigo) not in (8, 9):
        return []
    tab, pre, exc, epre = (("NCM_APLICAVEL", "NCMA", "EXCECAO_NCM_APLICAVEL", "ENCM") if len(codigo) == 8 else
                           ("NBS_APLICAVEL", "NBSA", "EXCECAO_NBS_APLICAVEL", "ENBS"))
    col = "NCM" if len(codigo) == 8 else "NBS"
    con = _con()
    try:
        linhas = con.execute(
            f"select a.{pre}_ID, a.{pre}_{col}_CD, c.CLTR_CD, c.CLTR_DESCRICAO, a.{pre}_INICIO_VIGENCIA, "
            f"a.{pre}_FIM_VIGENCIA, c.CLTR_INICIO_VIGENCIA, c.CLTR_FIM_VIGENCIA "
            f"from {tab} a join CLASSIFICACAO_TRIBUTARIA c on c.CLTR_ID = a.{pre}_CLTR_ID "
            f"where c.CLTR_SITR_ID in (select TRST_SITR_ID from TRIBUTO_SITUACAO_TRIBUTARIA t "
            f"join TRIBUTO b on b.TBTO_ID = t.TRST_TBTO_ID where b.TBTO_SIGLA = 'CBS')").fetchall()
        excecoes = {}
        for eid, ecod, ei, ef in con.execute(
                f"select {epre}_{pre}_ID, {epre}_{col}_CD, {epre}_INICIO_VIGENCIA, {epre}_FIM_VIGENCIA from {exc}"):
            if _vigente(ei, ef, d):
                excecoes.setdefault(eid, []).append(ecod)
    finally:
        con.close()
    vistos, out = set(), []
    for aid, prefixo, cct, desc, ai, af, ci, cf in linhas:
        if not codigo.startswith(prefixo) or not _vigente(ai, af, d) or not _vigente(ci, cf, d):
            continue
        if any(codigo.startswith(e) for e in excecoes.get(aid, [])):
            continue
        if cct not in vistos:
            vistos.add(cct)
            out.append((cct, desc))
    return sorted(out)
