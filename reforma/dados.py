"""Consultas às tabelas oficiais (dados abertos) com cache em memória."""
import datetime as dt
import threading

from . import motores

_cache = {}
_lock = threading.Lock()


def _data(d):
    if d is None:
        return dt.date.today().isoformat()
    return d.isoformat() if hasattr(d, "isoformat") else str(d)


def _cacheado(chave, fn):
    with _lock:
        if chave in _cache:
            return _cache[chave]
    v = fn()
    with _lock:
        _cache[chave] = v
    return v


R = "/calculadora/dados-abertos"


def ufs():
    return _cacheado("ufs", lambda: sorted(motores.regime.get(f"{R}/ufs"), key=lambda x: x["sigla"]))


def municipios(sigla):
    return _cacheado(("mun", sigla), lambda: motores.regime.get(f"{R}/ufs/municipios", siglaUf=sigla))


def classificacoes(data=None):
    d = _data(data)
    return _cacheado(("cct", d), lambda: motores.regime.get(f"{R}/classificacoes-tributarias/cbs-ibs", data=d))


def fundamentacoes(data=None):
    d = _data(data)
    return _cacheado(("fund", d), lambda: motores.regime.get(f"{R}/fundamentacoes-legais", data=d))


def ncms(data=None):
    d = _data(data)
    return _cacheado(("ncm", d), lambda: motores.regime.get(f"{R}/ncm/vigentes", data=d))


def nbss(data=None):
    d = _data(data)
    return _cacheado(("nbs", d), lambda: motores.regime.get(f"{R}/nbs/lista", data=d))


def ncm_detalhe(ncm, data=None):
    return motores.regime.get(f"{R}/ncm", ncm=ncm, data=_data(data))


def nbs_detalhe(nbs, data=None):
    return motores.regime.get(f"{R}/nbs", nbs=nbs, data=_data(data))


def ncm_aplicavel(cct, ncm, data=None):
    return motores.regime.get(f"{R}/classificacoes-tributarias/ncm-aplicavel", cClassTrib=cct, ncm=ncm,
                              dataOcorrenciaFatoGerador=_data(data))


def nbs_aplicavel(cct, nbs, data=None):
    return motores.regime.get(f"{R}/classificacoes-tributarias/nbs-aplicavel", cClassTrib=cct, nbs=nbs,
                              dataOcorrenciaFatoGerador=_data(data))


def aliquotas_referencia(data):
    """União e todas as UFs (só existem para 2026)."""
    d = _data(data)

    def carregar():
        out = []
        try:
            u = motores.regime.get(f"{R}/aliquota-uniao", data=d)["aliquotaReferencia"]
        except motores.ErroMotor:
            return []
        out.append({"ente": "União (CBS)", "codigo": "—", "aliquota": u})
        for uf in ufs():
            try:
                a = motores.regime.get(f"{R}/aliquota-uf", codigoUf=uf["codigo"], data=d)["aliquotaReferencia"]
            except motores.ErroMotor:
                a = None
            out.append({"ente": f"{uf['sigla']} — {uf['nome'].title()} (IBS estadual)", "codigo": uf["codigo"],
                        "aliquota": a})
        return out
    return _cacheado(("aliq", d), carregar)


def aliquota_municipio(cod, data):
    try:
        return motores.regime.get(f"{R}/aliquota-municipio", codigoMunicipio=cod, data=_data(data))[
            "aliquotaReferencia"]
    except motores.ErroMotor:
        return None


def atividades_simples(data=None):
    d = _data(data)
    return _cacheado(("ativ", d), lambda: motores.simples.get("/calculadora/simples-nacional/atividades", data=d))


def descricao_erro_regime(codigo):
    return motores.regime.get("/calculadora/observabilidade/erros", codigo=codigo)


def versao_base():
    try:
        return motores.regime.get(f"{R}/versao")
    except Exception:
        return None
