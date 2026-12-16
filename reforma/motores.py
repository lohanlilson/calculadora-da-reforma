"""Motores oficiais da Receita Federal rodando no próprio computador.

- regime:  Calculadora de Tributos — Regime Regular (Java/Spring Boot, CBS/IBS/IS e dados abertos)
- simples: Calculadora de Tributos — Simples Nacional (Java/Spring Boot)
- danfse-lote: gerador de DANFSe (Go), chamado por linha de comando, sem servidor

Os servidores Java escutam só em 127.0.0.1, em portas livres escolhidas na hora, e morrem junto
com a Calculadora da Reforma (no Windows, por um Job Object com KILL_ON_JOB_CLOSE).
"""
import json
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from . import pasta_dados, pasta_motores

WIN = os.name == "nt"
CREATE_NO_WINDOW = 0x08000000


class ErroMotor(Exception):
    def __init__(self, msg, status=None, corpo=None):
        super().__init__(msg)
        self.status = status
        self.corpo = corpo


# --------------------------------------------------------------------------- Job Object (Windows)
_job = None


def _job_windows():
    """Cria (uma vez) um Job Object que encerra os filhos quando a Calculadora da Reforma fecha ou trava."""
    global _job
    if not WIN or _job is not None:
        return _job
    try:
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)

        class IO_COUNTERS(ctypes.Structure):
            _fields_ = [(n, ctypes.c_ulonglong) for n in ("r", "w", "o", "rb", "wb", "ob")]

        class BASIC(ctypes.Structure):
            _fields_ = [("PerProcessUserTimeLimit", ctypes.c_longlong), ("PerJobUserTimeLimit", ctypes.c_longlong),
                        ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                        ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                        ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD),
                        ("SchedulingClass", wintypes.DWORD)]

        class EXT(ctypes.Structure):
            _fields_ = [("BasicLimitInformation", BASIC), ("IoInfo", IO_COUNTERS),
                        ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                        ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]

        k32.CreateJobObjectW.restype = wintypes.HANDLE
        h = k32.CreateJobObjectW(None, None)
        info = EXT()
        info.BasicLimitInformation.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        k32.SetInformationJobObject(wintypes.HANDLE(h), 9, ctypes.byref(info), ctypes.sizeof(info))
        _job = (k32, h)
    except Exception:
        _job = False
    return _job


def _anexar_job(proc):
    j = _job_windows()
    if not j:
        return
    try:
        import ctypes
        from ctypes import wintypes
        k32, h = j
        k32.OpenProcess.restype = wintypes.HANDLE
        hp = k32.OpenProcess(0x0001 | 0x0100, False, proc.pid)  # TERMINATE | SET_QUOTA
        if hp:
            k32.AssignProcessToJobObject(wintypes.HANDLE(h), wintypes.HANDLE(hp))
            k32.CloseHandle(wintypes.HANDLE(hp))
    except Exception:
        pass


# --------------------------------------------------------------------------- utilidades
def porta_livre():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def achar_java():
    base = pasta_motores()
    exe = "java.exe" if WIN else "java"
    cands = [os.path.join(base, "jre", "bin", exe)]
    if os.environ.get("REFORMA_JAVA"):
        cands.insert(0, os.environ["REFORMA_JAVA"])
    if os.environ.get("JAVA_HOME"):
        cands.append(os.path.join(os.environ["JAVA_HOME"], "bin", exe))
    for c in cands:
        if c and os.path.exists(c):
            return c
    return None


def achar_danfse():
    base = pasta_motores()
    for n in ("danfse-lote.exe", "danfse-lote"):
        p = os.path.join(base, n)
        if os.path.exists(p):
            return p
    return None


# --------------------------------------------------------------------------- servidor Java
class ServidorJava:
    def __init__(self, nome, jar, sonda, memoria_mb):
        self.nome = nome
        self.jar = jar
        self.sonda = sonda  # caminho GET que responde 200 quando o motor está pronto
        self.memoria_mb = memoria_mb
        self.porta = None
        self.proc = None
        self.estado = "parado"  # parado | iniciando | pronto | erro
        self.erro = ""
        self._lock = threading.Lock()
        self._evento = threading.Event()
        self.ouvintes = []  # callbacks(estado) chamados em outra thread

    # ---- ciclo de vida
    def _mudar(self, estado, erro=""):
        self.estado, self.erro = estado, erro
        if estado in ("pronto", "erro"):
            self._evento.set()
        for f in list(self.ouvintes):
            try:
                f(self)
            except Exception:
                pass

    def iniciar(self):
        with self._lock:
            if self.estado in ("iniciando", "pronto"):
                return
            self._evento.clear()
            self._mudar("iniciando")
        threading.Thread(target=self._subir, daemon=True, name=f"motor-{self.nome}").start()

    def _subir(self):
        java = achar_java()
        base = pasta_motores()
        jar = os.path.join(base, self.jar)
        if not java:
            return self._mudar("erro", "Java do motor não encontrado (pasta motores\\jre).")
        if not os.path.exists(jar):
            return self._mudar("erro", f"Arquivo do motor não encontrado: {self.jar}")
        if not os.path.exists(os.path.join(base, "calculadora", "db", "calculadora-pro.db")):
            return self._mudar("erro", "Banco de dados das tabelas oficiais não encontrado.")
        self.porta = porta_livre()
        cmd = [java, f"-Xmx{self.memoria_mb}m", "-Xss512k", "-XX:+UseSerialGC", "-XX:TieredStopAtLevel=1",
               "-XX:-UsePerfData", "-Dfile.encoding=UTF-8", "-Djava.awt.headless=true",
               "-Dspring.profiles.active=offline", f"-Dserver.port={self.porta}", "-Dserver.address=127.0.0.1",
               "-Dmanagement.server.port=-1", "-Dspring.main.banner-mode=off", "-Dlogging.level.root=WARN",
               "-Dspringdoc.api-docs.enabled=false", "-Dspringdoc.swagger-ui.enabled=false",
               "-jar", jar]
        log = open(os.path.join(pasta_dados("logs"), f"{self.nome}.log"), "w", encoding="utf-8", errors="replace")
        kw = dict(cwd=base, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
        if WIN:
            kw["creationflags"] = CREATE_NO_WINDOW
        env = dict(os.environ)
        for k in ("JAVA_TOOL_OPTIONS", "_JAVA_OPTIONS", "JDK_JAVA_OPTIONS"):
            env.pop(k, None)  # opções globais da máquina podem quebrar o motor
        kw["env"] = env
        try:
            self.proc = subprocess.Popen(cmd, **kw)
        except Exception as e:
            return self._mudar("erro", f"Não foi possível iniciar o motor: {e}")
        _anexar_job(self.proc)
        limite = time.time() + 180
        while time.time() < limite:
            if self.proc.poll() is not None:
                return self._mudar("erro", f"O motor fechou ao iniciar (código {self.proc.returncode}). "
                                           f"Veja {log.name}")
            try:
                with urllib.request.urlopen(self.url(self.sonda), timeout=3) as r:
                    if r.status == 200:
                        return self._mudar("pronto")
            except Exception:
                pass
            time.sleep(0.5)
        self.parar()
        self._mudar("erro", "O motor demorou demais para iniciar.")

    def parar(self):
        p, self.proc = self.proc, None
        if p and p.poll() is None:
            try:
                p.terminate()
                p.wait(5)
            except Exception:
                try:
                    p.kill()
                except Exception:
                    pass
        if self.estado != "erro":
            self.estado = "parado"

    def aguardar(self, timeout=200):
        if self.estado == "parado":
            self.iniciar()
        self._evento.wait(timeout)
        if self.estado != "pronto":
            raise ErroMotor(self.erro or "Motor indisponível.")

    # ---- HTTP
    def url(self, caminho, params=None):
        u = f"http://127.0.0.1:{self.porta}/api{caminho}"
        if params:
            u += "?" + urllib.parse.urlencode({k: v for k, v in params.items() if v not in (None, "")})
        return u

    def requisitar(self, metodo, caminho, params=None, corpo=None, tipo="application/json", timeout=60,
                   bruto=False):
        self.aguardar()
        dados = None
        hdr = {"Accept": "application/json, application/xml, */*"}
        if corpo is not None:
            dados = corpo if isinstance(corpo, (bytes, bytearray)) else json.dumps(corpo).encode("utf-8")
            hdr["Content-Type"] = tipo
        req = urllib.request.Request(self.url(caminho, params), data=dados, method=metodo, headers=hdr)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                b = r.read()
                if bruto:
                    return b, dict(r.headers)
                return json.loads(b.decode("utf-8")) if b else None
        except urllib.error.HTTPError as e:
            corpo_erro = e.read().decode("utf-8", "replace")
            msg = corpo_erro
            try:
                j = json.loads(corpo_erro)
                msg = j.get("detail") or j.get("title") or j.get("mensagem") or corpo_erro
                if j.get("erros"):
                    msg = "; ".join(x.get("detail") or x.get("title") or "" for x in j["erros"])
            except Exception:
                pass
            raise ErroMotor(msg or f"HTTP {e.code}", e.code, corpo_erro)
        except urllib.error.URLError as e:
            raise ErroMotor(f"Motor sem resposta: {e.reason}")

    def get(self, caminho, **params):
        return self.requisitar("GET", caminho, params=params)

    def post(self, caminho, corpo, **params):
        return self.requisitar("POST", caminho, params=params, corpo=corpo)


regime = ServidorJava("regime", "regime.jar", "/calculadora/dados-abertos/ufs", 384)
simples = ServidorJava("simples", "simples.jar", "/versao", 256)
TODOS = (regime, simples)


def parar_todos():
    for m in TODOS:
        m.parar()


# --------------------------------------------------------------------------- DANFSe
def gerar_danfse(itens, stc=0, canhoto=True, progresso=None, cancelado=None):
    """itens: lista de (xml, pdf). Chama progresso(i, ok, erro) a cada nota. Devolve lista de resultados."""
    exe = achar_danfse()
    if not exe:
        raise ErroMotor("Gerador de DANFSe não encontrado (motores\\danfse-lote).")
    pedido = json.dumps({"stc": int(stc), "canhoto": bool(canhoto),
                         "itens": [{"xml": x, "pdf": p} for x, p in itens]})
    kw = dict(stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if WIN:
        kw["creationflags"] = CREATE_NO_WINDOW
    proc = subprocess.Popen([exe], **kw)
    _anexar_job(proc)
    proc.stdin.write(pedido.encode("utf-8"))
    proc.stdin.close()
    res = []
    for linha in proc.stdout:
        if cancelado and cancelado():
            proc.kill()
            break
        try:
            r = json.loads(linha.decode("utf-8"))
        except Exception:
            continue
        if r.get("i", -1) < 0:
            proc.wait()
            raise ErroMotor(r.get("erro") or "Falha no gerador de DANFSe")
        res.append(r)
        if progresso:
            progresso(r["i"], r.get("ok", False), r.get("erro", ""))
    proc.wait()
    return res


if __name__ == "__main__":  # teste rápido: python -m reforma.motores
    regime.iniciar()
    simples.iniciar()
    t = time.time()
    regime.aguardar()
    simples.aguardar()
    print("prontos em", round(time.time() - t, 1), "s")
    print(len(regime.get("/calculadora/dados-abertos/ufs")), "UFs")
    parar_todos()
    sys.exit(0)
