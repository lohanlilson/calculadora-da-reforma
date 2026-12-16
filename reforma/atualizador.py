"""Atualização automática pelo próprio programa.

1. Consulta a última Release no GitHub (sem enviar dados do usuário).
2. Baixa o instalador para a pasta temporária e confere o SHA-256 informado pelo GitHub.
3. Executa o instalador em modo silencioso com /RELANCAR=1: ele fecha o programa, instala por cima
   (mantendo configurações) e abre a versão nova sozinho.
"""
import hashlib
import json
import os
import re
import tempfile
import urllib.request

from . import APP_NAME, UPDATE_REPO, __version__

API = f"https://api.github.com/repos/{UPDATE_REPO}/releases/latest"
NOME_SETUP = "Calculadora-da-Reforma-Setup"


class ErroAtualizacao(Exception):
    pass


def versao_tupla(v):
    return tuple(int(x) for x in re.findall(r"\d+", v or "0"))[:4]


def consultar(timeout=8):
    """Devolve dict com a última versão publicada (ou None se não houver Release)."""
    req = urllib.request.Request(API, headers={"User-Agent": APP_NAME, "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        d = json.loads(r.read().decode("utf-8"))
    tag = (d.get("tag_name") or "").lstrip("vV")
    ativo = None
    for a in d.get("assets", []):
        if re.fullmatch(rf"{NOME_SETUP}-[\d.]+\.exe", a.get("name", "")):
            ativo = a
            break
    if ativo is None:
        ativo = next((a for a in d.get("assets", []) if a.get("name") == f"{NOME_SETUP}.exe"), None)
    digest = (ativo or {}).get("digest") or ""
    return {"versao": tag, "notas": (d.get("body") or "").strip(),
            "url": (ativo or {}).get("browser_download_url"), "tamanho": (ativo or {}).get("size") or 0,
            "sha256": digest.split(":", 1)[1].lower() if digest.startswith("sha256:") else None,
            "pagina": d.get("html_url")}


def verificar():
    """Devolve o dict da versão nova, ou None se o programa já está atualizado."""
    info = consultar()
    if info["versao"] and versao_tupla(info["versao"]) > versao_tupla(__version__) and info["url"]:
        return info
    return None


def baixar(info, progresso=None, cancelado=None):
    """Baixa o instalador e confere o SHA-256. progresso(baixado, total)."""
    pasta = os.path.join(tempfile.gettempdir(), "CalculadoraDaReforma-atualizacao")
    os.makedirs(pasta, exist_ok=True)
    destino = os.path.join(pasta, f"{NOME_SETUP}-{info['versao']}.exe")
    parcial = destino + ".parcial"
    h = hashlib.sha256()
    req = urllib.request.Request(info["url"], headers={"User-Agent": APP_NAME})
    with urllib.request.urlopen(req, timeout=30) as r, open(parcial, "wb") as f:
        total = int(r.headers.get("Content-Length") or info.get("tamanho") or 0)
        feito = 0
        while True:
            if cancelado and cancelado():
                f.close()
                os.remove(parcial)
                raise ErroAtualizacao("Download cancelado.")
            bloco = r.read(256 * 1024)
            if not bloco:
                break
            f.write(bloco)
            h.update(bloco)
            feito += len(bloco)
            if progresso:
                progresso(feito, total)
    if total and feito != total:
        os.remove(parcial)
        raise ErroAtualizacao("O download veio incompleto. Tente de novo.")
    if info.get("sha256") and h.hexdigest() != info["sha256"]:
        os.remove(parcial)
        raise ErroAtualizacao("O arquivo baixado não confere com o publicado (SHA-256). Atualização cancelada.")
    if os.path.exists(destino):
        os.remove(destino)
    os.replace(parcial, destino)
    return destino


def instalar(caminho):
    """Abre o instalador em modo silencioso (o Windows pede a confirmação de administrador)."""
    args = "/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /CLOSEAPPLICATIONS /RELANCAR=1"
    if os.name != "nt":
        raise ErroAtualizacao("A atualização automática só funciona no Windows.")
    os.startfile(caminho, "open", args)  # ShellExecute: permite o pedido de elevação (UAC)
