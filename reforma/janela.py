"""Janela principal da Calculadora da Reforma."""
import json
import os
import urllib.request

from PySide6.QtCore import QObject, QTimer, QUrl, Signal
from PySide6.QtGui import QAction, QDesktopServices, QIcon
from PySide6.QtWidgets import QFrame, QHBoxLayout, QMainWindow, QMessageBox, QTabWidget, QVBoxLayout, QWidget

from . import APP_NAME, AUTHOR, EMAIL, UPDATE_REPO, __version__, dados, motores, pasta_dados, resource
from .aba_danfse import AbaDanfse
from .aba_regime import AbaRegime
from .aba_simples import AbaSimples
from .aba_tabelas import AbaTabelas
from .comum import Selo, em_segundo_plano, rotulo


class _PonteMotor(QObject):
    mudou = Signal(object)


def _versao_tupla(v):
    import re
    return tuple(int(x) for x in re.findall(r"\d+", v or "0"))[:4]


def verificar_atualizacao():
    req = urllib.request.Request(f"https://api.github.com/repos/{UPDATE_REPO}/releases/latest",
                                 headers={"User-Agent": APP_NAME})
    with urllib.request.urlopen(req, timeout=8) as r:
        d = json.loads(r.read().decode("utf-8"))
    tag = (d.get("tag_name") or "").lstrip("v")
    return tag if _versao_tupla(tag) > _versao_tupla(__version__) else None


class Janela(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} — CBS · IBS · IS")
        ic = resource("assets", "reforma.ico")
        if os.path.exists(ic):
            self.setWindowIcon(QIcon(ic))
        self.resize(1280, 820)

        central = QWidget()
        raiz = QVBoxLayout(central)
        raiz.setContentsMargins(14, 12, 14, 8)
        raiz.setSpacing(10)

        hero = QFrame()
        hero.setObjectName("Hero")
        lh = QHBoxLayout(hero)
        lh.setContentsMargins(20, 14, 20, 14)
        tit = QVBoxLayout()
        tit.setSpacing(2)
        tit.addWidget(rotulo(APP_NAME, "HeroTitle"))
        tit.addWidget(rotulo("Simulação de CBS, IBS e IS, tabelas oficiais e DANFSe — com as calculadoras de "
                             "código aberto da Receita Federal, rodando no seu computador.", "HeroSub"))
        lh.addLayout(tit, 1)
        selos = QVBoxLayout()
        self.selo_regime = Selo()
        self.selo_simples = Selo()
        for s, nome in ((self.selo_regime, "Regime regular"), (self.selo_simples, "Simples Nacional")):
            linha = QHBoxLayout()
            linha.addWidget(rotulo(nome, "HeroSub"))
            linha.addWidget(s)
            selos.addLayout(linha)
        lh.addLayout(selos)
        raiz.addWidget(hero)

        self.abas = QTabWidget()
        self.regime = AbaRegime()
        self.simples = AbaSimples()
        self.tabelas = AbaTabelas()
        self.danfse = AbaDanfse()
        self.abas.addTab(self.regime, "Regime regular")
        self.abas.addTab(self.simples, "Simples Nacional")
        self.abas.addTab(self.tabelas, "Tabelas oficiais")
        self.abas.addTab(self.danfse, "DANFSe em lote")
        raiz.addWidget(self.abas, 1)
        self.setCentralWidget(central)
        self.statusBar().showMessage("Iniciando as calculadoras oficiais…")

        for a in (self.regime, self.simples, self.tabelas, self.danfse):
            a.status.connect(lambda m: self.statusBar().showMessage(m, 12000))
        self.simples.precisa_motor.connect(motores.simples.iniciar)
        self.abas.currentChanged.connect(self._aba_mudou)

        self._menu()
        self.ponte = _PonteMotor()
        self.ponte.mudou.connect(self._motor_mudou)
        for m in motores.TODOS:
            m.ouvintes.append(self.ponte.mudou.emit)
        motores.regime.iniciar()
        QTimer.singleShot(4000, self._checar_update)

    # ------------------------------------------------------------ menu
    def _menu(self):
        m = self.menuBar().addMenu("&Ajuda")
        a = QAction("Verificar atualizações", self)
        a.triggered.connect(lambda: self._checar_update(manual=True))
        m.addAction(a)
        a = QAction("Abrir pasta de registros (logs)", self)
        a.triggered.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(pasta_dados("logs"))))
        m.addAction(a)
        a = QAction("Reiniciar motores", self)
        a.triggered.connect(self._reiniciar)
        m.addAction(a)
        m.addSeparator()
        a = QAction(f"Sobre a {APP_NAME}", self)
        a.triggered.connect(self._sobre)
        m.addAction(a)

    def _sobre(self):
        v = dados.versao_base() if motores.regime.estado == "pronto" else None
        base = f"<br>Calculadora oficial {v.get('versaoApp')} · base de dados {v.get('versaoDb')} de " \
               f"{v.get('dataVersaoDb')}" if v else ""
        QMessageBox.about(self, f"Sobre a {APP_NAME}", f"""
<h3>{APP_NAME} {__version__}</h3>
<p>Assistente da Reforma Tributária do Consumo (LC 214/2025) para escritórios de contabilidade.</p>
<p>Usa os projetos de código aberto publicados pela Receita Federal e pelo Serpro (Portaria Cotec nº 342/2026,
licença MIT): Calculadora de Tributos — Regime Regular, Calculadora de Tributos — Simples Nacional e
DANFSe Service.{base}</p>
<p>Os resultados são simulações de apoio e não substituem a análise do contador nem têm efeito normativo.</p>
<p>© 2026 {AUTHOR} — {EMAIL}</p>""")

    def _reiniciar(self):
        motores.parar_todos()
        motores.regime.iniciar()
        motores.simples.iniciar()

    # ------------------------------------------------------------ motores
    def _aba_mudou(self, i):
        if self.abas.widget(i) is self.simples and motores.simples.estado in ("parado", "erro"):
            motores.simples.iniciar()

    def _motor_mudou(self, m):
        selo = self.selo_regime if m is motores.regime else self.selo_simples
        selo.definir(m.estado, m.erro)
        if m.estado == "erro":
            self.statusBar().showMessage(f"{m.nome}: {m.erro}")
        if m is motores.regime and m.estado == "pronto":
            self.statusBar().showMessage("Calculadora do regime regular pronta.", 8000)
            self.regime.motor_pronto()
            self.tabelas.motor_pronto()
            # o Simples sobe em seguida, já em segundo plano
            QTimer.singleShot(1500, motores.simples.iniciar)
        if m.estado == "pronto" and motores.regime.estado == "pronto" and motores.simples.estado == "pronto":
            self.simples.motores_prontos()
            if self.tabelas.lista.currentRow() == 4:
                self.tabelas.motor_pronto()

    # ------------------------------------------------------------ atualização
    def _checar_update(self, manual=False):
        def ok(tag):
            if tag:
                r = QMessageBox.question(self, "Atualização disponível",
                                         f"A {APP_NAME} {tag} está disponível (você tem o {__version__}). Baixar agora?")
                if r == QMessageBox.Yes:
                    QDesktopServices.openUrl(QUrl(f"https://github.com/{UPDATE_REPO}/releases/latest/download/"
                                                  f"{APP_NAME}-Setup.exe"))
            elif manual:
                QMessageBox.information(self, "Atualizações", f"Você já tem a versão mais recente ({__version__}).")

        def falhou(msg):
            if manual:
                QMessageBox.information(self, "Atualizações", "Não foi possível verificar agora (sem internet?).")

        em_segundo_plano(verificar_atualizacao, ao_terminar=ok, ao_falhar=falhou)

    def closeEvent(self, e):
        motores.parar_todos()
        super().closeEvent(e)
