"""Janela principal da Calculadora da Reforma."""
import os

from PySide6.QtCore import QObject, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QAction, QDesktopServices, QIcon
from PySide6.QtWidgets import (QApplication, QFrame, QHBoxLayout, QMainWindow, QMessageBox, QProgressDialog, QTabWidget,
                               QVBoxLayout, QWidget)

from . import APP_NAME, AUTHOR, EMAIL, __version__, atualizador, dados, motores, pasta_dados, resource, tema
from .aba_danfse import AbaDanfse
from .aba_inicio import AbaInicio
from .aba_regime import AbaRegime
from .aba_simples import AbaSimples
from .aba_tabelas import AbaTabelas
from .comum import Selo, em_segundo_plano, rotulo


def tema_escuro_salvo():
    from PySide6.QtCore import QSettings
    v = QSettings("LohanLilson", "CalculadoraDaReforma").value("tema_escuro", False)
    return v in (True, "true", "1", 1)


class _PonteMotor(QObject):
    mudou = Signal(object)


class _PonteDownload(QObject):
    progresso = Signal(int, int)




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
        lh.setContentsMargins(20, 12, 20, 12)
        tit = QVBoxLayout()
        tit.setSpacing(1)
        tit.addWidget(rotulo(APP_NAME, "HeroTitle"))
        tit.addWidget(rotulo("CBS, IBS e Imposto Seletivo com as calculadoras oficiais da Receita Federal",
                             "HeroSub"))
        lh.addLayout(tit, 1)
        self.selo = Selo()
        lh.addWidget(self.selo)
        raiz.addWidget(hero)

        self.abas = QTabWidget()
        self.inicio = AbaInicio()
        self.regime = AbaRegime()
        self.simples = AbaSimples()
        self.tabelas = AbaTabelas()
        self.danfse = AbaDanfse()
        self.abas.addTab(self.inicio, "Início")
        self.abas.addTab(self.regime, "Calcular — regime normal")
        self.abas.addTab(self.simples, "Calcular — Simples Nacional")
        self.abas.addTab(self.tabelas, "Consultar tabelas")
        self.abas.addTab(self.danfse, "PDF de notas de serviço")
        self.inicio.ir_para.connect(self.abas.setCurrentIndex)
        raiz.addWidget(self.abas, 1)
        self.setCentralWidget(central)
        self.statusBar().showMessage("Preparando as calculadoras oficiais…")

        for a in (self.inicio, self.regime, self.simples, self.tabelas, self.danfse):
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
        ex = self.menuBar().addMenu("&Exibir")
        self.acao_escuro = QAction("Tema escuro", self, checkable=True)
        self.acao_escuro.setChecked(tema_escuro_salvo())
        self.acao_escuro.toggled.connect(self._tema)
        ex.addAction(self.acao_escuro)
        m = self.menuBar().addMenu("&Ajuda")
        a = QAction("Verificar atualizações", self)
        a.triggered.connect(lambda: self._checar_update(manual=True))
        m.addAction(a)
        a = QAction("Abrir pasta de registros (logs)", self)
        a.triggered.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(pasta_dados("logs"))))
        m.addAction(a)
        a = QAction("Reiniciar calculadoras", self)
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

    def _tema(self, escuro):
        from PySide6.QtCore import QSettings
        QSettings("LohanLilson", "CalculadoraDaReforma").setValue("tema_escuro", bool(escuro))
        tema.aplicar(QApplication.instance(), bool(escuro))
        self.selo.definir(self._estado_geral()[0], self._estado_geral()[1])

    def _estado_geral(self):
        r = motores.regime
        if r.estado == "erro":
            return "erro", r.erro
        return r.estado, ""

    def _reiniciar(self):
        motores.parar_todos()
        motores.regime.iniciar()
        motores.simples.iniciar()

    # ------------------------------------------------------------ motores
    def _aba_mudou(self, i):
        if self.abas.widget(i) is self.simples and motores.simples.estado in ("parado", "erro"):
            motores.simples.iniciar()

    def _motor_mudou(self, m):
        est, erro = self._estado_geral()
        self.selo.definir(est, erro)
        self.inicio.definir_estado(est, erro)
        if m.estado == "erro":
            self.statusBar().showMessage(f"Calculadora {m.nome}: {m.erro}")
        if m is motores.regime and m.estado == "pronto":
            self.statusBar().showMessage("Calculadoras prontas.", 8000)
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
        def ok(info):
            if info:
                self._oferecer_update(info)
            elif manual:
                QMessageBox.information(self, "Atualizações", f"Você já tem a versão mais recente ({__version__}).")

        def falhou(msg):
            if manual:
                QMessageBox.information(self, "Atualizações", "Não foi possível verificar agora (sem internet?).")

        em_segundo_plano(atualizador.verificar, ao_terminar=ok, ao_falhar=falhou)

    def _oferecer_update(self, info):
        caixa = QMessageBox(self)
        caixa.setWindowTitle("Atualização disponível")
        caixa.setIcon(QMessageBox.Information)
        mb = f" ({info['tamanho'] / 1048576:.0f} MB)" if info.get("tamanho") else ""
        caixa.setText(f"<b>{APP_NAME} {info['versao']}</b> está disponível. Você tem a {__version__}.")
        caixa.setInformativeText(f"Atualizar agora{mb}? O programa baixa a versão nova, instala e abre de novo "
                                 "sozinho. O Windows vai pedir permissão para instalar.")
        if info.get("notas"):
            caixa.setDetailedText(info["notas"])
        b_sim = caixa.addButton("Atualizar agora", QMessageBox.AcceptRole)
        caixa.addButton("Depois", QMessageBox.RejectRole)
        caixa.exec()
        if caixa.clickedButton() is b_sim:
            self._baixar_update(info)

    def _baixar_update(self, info):
        dlg = QProgressDialog("Baixando a atualização…", "Cancelar", 0, 100, self)
        dlg.setWindowTitle("Atualizando")
        dlg.setWindowModality(Qt.WindowModal)
        dlg.setMinimumDuration(0)
        dlg.setAutoClose(False)
        dlg.setValue(0)
        ponte = _PonteDownload(self)
        self._ponte_download = ponte
        cancelar = {"v": False}
        dlg.canceled.connect(lambda: cancelar.update(v=True))

        def prog(feito, total):
            if total:
                dlg.setValue(int(feito * 100 / total))
                dlg.setLabelText(f"Baixando a atualização… {feito / 1048576:.0f} de {total / 1048576:.0f} MB")

        ponte.progresso.connect(prog)

        def baixou(caminho):
            dlg.setLabelText("Abrindo o instalador…")
            dlg.setCancelButton(None)
            try:
                atualizador.instalar(caminho)
            except Exception as e:  # noqa: BLE001
                dlg.close()
                QMessageBox.warning(self, "Atualização", f"Não foi possível abrir o instalador: {e}")
                return
            # o instalador fecha e reabre o programa; sai já para liberar os arquivos
            motores.parar_todos()
            QTimer.singleShot(300, QApplication.instance().quit)

        def falhou(msg):
            dlg.close()
            if not cancelar["v"]:
                r = QMessageBox.question(self, "Atualização", f"{msg}\n\nAbrir a página de download no navegador?")
                if r == QMessageBox.Yes and info.get("pagina"):
                    QDesktopServices.openUrl(QUrl(info["pagina"]))

        em_segundo_plano(atualizador.baixar, info, progresso=ponte.progresso.emit, cancelado=lambda: cancelar["v"],
                         ao_terminar=baixou, ao_falhar=falhou)

    def closeEvent(self, e):
        motores.parar_todos()
        super().closeEvent(e)
