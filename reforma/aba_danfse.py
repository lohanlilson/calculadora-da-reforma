"""Aba "DANFSe em lote": PDFs das NFS-e a partir dos XMLs, com o gerador oficial."""
import os

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFileDialog, QHBoxLayout, QLabel, QLineEdit, QProgressBar,
                               QPushButton, QRadioButton, QTableWidgetItem, QVBoxLayout, QWidget)

from . import motores, tema
from .comum import abrir_arquivo, aviso, card, em_segundo_plano, nova_tabela, rotulo


class _Ponte(QObject):
    progresso = Signal(int, bool, str)


class AbaDanfse(QWidget):
    status = Signal(str)

    def __init__(self):
        super().__init__()
        self._xmls = []
        self._rodando = False
        self._cancelar = False
        self.ponte = _Ponte()
        self.ponte.progresso.connect(self._progresso)

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(14, 14, 14, 14)
        raiz.setSpacing(10)

        topo = card()
        lt = QVBoxLayout(topo)
        lt.setContentsMargins(14, 12, 14, 12)
        lt.addWidget(rotulo("Escolha os XMLs das NFS-e (padrão nacional). A Calculadora da Reforma gera um PDF do DANFSe para "
                            "cada nota, com o mesmo gerador da Receita Federal — tudo no seu computador.",
                            "Muted", True))
        l1 = QHBoxLayout()
        self.b_arq = QPushButton("Adicionar XMLs…")
        self.b_pasta = QPushButton("Adicionar pasta…")
        self.sub = QCheckBox("Incluir subpastas")
        self.sub.setChecked(True)
        self.b_limpar = QPushButton("Limpar lista")
        for w in (self.b_arq, self.b_pasta, self.sub, self.b_limpar):
            l1.addWidget(w)
        l1.addStretch(1)
        lt.addLayout(l1)
        l2 = QHBoxLayout()
        l2.addWidget(rotulo("Situação no PDF:", "Muted"))
        self.stc = QComboBox()
        self.stc.addItem("Válida", 0)
        self.stc.addItem("Substituída", 1)
        self.stc.addItem("Cancelada", 2)
        l2.addWidget(self.stc)
        self.canhoto = QCheckBox("Com canhoto")
        self.canhoto.setChecked(True)
        l2.addWidget(self.canhoto)
        l2.addSpacing(18)
        self.junto = QRadioButton("Salvar PDF ao lado de cada XML")
        self.outra = QRadioButton("Salvar todos em:")
        self.junto.setChecked(True)
        self.destino = QLineEdit()
        self.destino.setPlaceholderText("Pasta de destino")
        self.b_dest = QPushButton("Escolher…")
        for w in (self.junto, self.outra, self.destino, self.b_dest):
            l2.addWidget(w)
        lt.addLayout(l2)
        raiz.addWidget(topo)

        caixa = card()
        lc = QVBoxLayout(caixa)
        lc.setContentsMargins(12, 10, 12, 10)
        bar = QHBoxLayout()
        self.info = rotulo("Nenhum XML na lista.")
        bar.addWidget(self.info)
        bar.addStretch(1)
        self.b_abrir = QPushButton("Abrir pasta dos PDFs")
        self.b_abrir.setEnabled(False)
        self.b_gerar = QPushButton("Gerar PDFs")
        self.b_gerar.setObjectName("Primary")
        bar.addWidget(self.b_abrir)
        bar.addWidget(self.b_gerar)
        lc.addLayout(bar)
        self.barra = QProgressBar()
        self.barra.setVisible(False)
        lc.addWidget(self.barra)
        self.tab = nova_tabela()
        self.tab.setColumnCount(3)
        self.tab.setHorizontalHeaderLabels(["Arquivo XML", "Situação", "PDF"])
        self.tab.horizontalHeader().setStretchLastSection(True)
        self.tab.setColumnWidth(0, 420)
        self.tab.setColumnWidth(1, 260)
        lc.addWidget(self.tab, 1)
        raiz.addWidget(caixa, 1)

        self.b_arq.clicked.connect(self._add_arquivos)
        self.b_pasta.clicked.connect(self._add_pasta)
        self.b_limpar.clicked.connect(self._limpar)
        self.b_dest.clicked.connect(self._escolher_destino)
        self.b_gerar.clicked.connect(self._gerar)
        self.b_abrir.clicked.connect(self._abrir)
        self.tab.cellDoubleClicked.connect(self._abrir_pdf)
        self.setAcceptDrops(True)

    # ------------------------------------------------------------ lista
    def adicionar(self, caminhos):
        novos = 0
        existentes = set(self._xmls)
        for c in caminhos:
            c = os.path.abspath(c)
            if c.lower().endswith(".xml") and c not in existentes:
                self._xmls.append(c)
                existentes.add(c)
                r = self.tab.rowCount()
                self.tab.insertRow(r)
                it = QTableWidgetItem(os.path.basename(c))
                it.setToolTip(c)
                self.tab.setItem(r, 0, it)
                self.tab.setItem(r, 1, QTableWidgetItem("Na fila"))
                self.tab.setItem(r, 2, QTableWidgetItem(""))
                novos += 1
        self.info.setText(f"{len(self._xmls)} XML(s) na lista.")
        return novos

    def _add_arquivos(self):
        arqs, _ = QFileDialog.getOpenFileNames(self, "Escolher XMLs de NFS-e", "", "XML (*.xml)")
        self.adicionar(arqs)

    def _add_pasta(self):
        p = QFileDialog.getExistingDirectory(self, "Escolher pasta com XMLs")
        if not p:
            return
        achados = []
        if self.sub.isChecked():
            for raiz, _, nomes in os.walk(p):
                achados += [os.path.join(raiz, n) for n in nomes if n.lower().endswith(".xml")]
        else:
            achados = [os.path.join(p, n) for n in os.listdir(p) if n.lower().endswith(".xml")]
        n = self.adicionar(sorted(achados))
        self.status.emit(f"{n} XML(s) adicionados de {p}.")

    def _limpar(self):
        if self._rodando:
            return
        self._xmls = []
        self.tab.setRowCount(0)
        self.info.setText("Nenhum XML na lista.")
        self.b_abrir.setEnabled(False)

    def _escolher_destino(self):
        p = QFileDialog.getExistingDirectory(self, "Pasta de destino dos PDFs")
        if p:
            self.destino.setText(p)
            self.outra.setChecked(True)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        caminhos = []
        for u in e.mimeData().urls():
            p = u.toLocalFile()
            if os.path.isdir(p):
                for raiz, _, nomes in os.walk(p):
                    caminhos += [os.path.join(raiz, n) for n in nomes if n.lower().endswith(".xml")]
            else:
                caminhos.append(p)
        self.adicionar(caminhos)

    # ------------------------------------------------------------ geração
    def _pdf_de(self, xml):
        nome = os.path.splitext(os.path.basename(xml))[0] + ".pdf"
        if self.outra.isChecked() and self.destino.text().strip():
            return os.path.join(self.destino.text().strip(), nome)
        return os.path.join(os.path.dirname(xml), nome)

    def _gerar(self):
        if self._rodando:
            self._cancelar = True
            return
        if not self._xmls:
            return aviso(self, "DANFSe", "Adicione os XMLs das NFS-e.")
        if self.outra.isChecked() and not self.destino.text().strip():
            return aviso(self, "DANFSe", "Escolha a pasta de destino.")
        itens = [(x, self._pdf_de(x)) for x in self._xmls]
        self._pdfs = [p for _, p in itens]
        for r in range(self.tab.rowCount()):
            self.tab.item(r, 1).setText("Na fila")
            self.tab.item(r, 1).setForeground(QColor(tema.atual["muted"]))
            self.tab.item(r, 2).setText("")
        self._rodando, self._cancelar, self._ok = True, False, 0
        self.b_gerar.setText("Parar")
        self.barra.setVisible(True)
        self.barra.setRange(0, len(itens))
        self.barra.setValue(0)
        em_segundo_plano(motores.gerar_danfse, itens, self.stc.currentData(), self.canhoto.isChecked(),
                         progresso=self.ponte.progresso.emit, cancelado=lambda: self._cancelar,
                         ao_terminar=self._fim, ao_falhar=self._erro)

    def _progresso(self, i, ok, erro):
        if 0 <= i < self.tab.rowCount():
            it = self.tab.item(i, 1)
            it.setText("PDF gerado" if ok else f"Erro: {erro}")
            it.setToolTip(erro)
            it.setForeground(QColor(tema.atual["ok"] if ok else tema.atual["danger"]))
            if ok:
                self._ok += 1
                p = QTableWidgetItem(self._pdfs[i])
                p.setToolTip("Duplo clique para abrir")
                self.tab.setItem(i, 2, p)
        self.barra.setValue(i + 1)

    def _fim(self, res):
        self._rodando = False
        self.b_gerar.setText("Gerar PDFs")
        self.barra.setVisible(False)
        self.b_abrir.setEnabled(self._ok > 0)
        erros = len(self._xmls) - self._ok
        msg = f"DANFSe: {self._ok} PDF(s) gerados" + (f", {erros} com erro ou não processados." if erros else ".")
        self.info.setText(msg)
        self.status.emit(msg)

    def _erro(self, msg):
        self._rodando = False
        self.b_gerar.setText("Gerar PDFs")
        self.barra.setVisible(False)
        aviso(self, "DANFSe", msg)

    def _abrir(self):
        if self.outra.isChecked() and self.destino.text().strip():
            abrir_arquivo(self.destino.text().strip())
        elif self._xmls:
            abrir_arquivo(os.path.dirname(self._xmls[0]))

    def _abrir_pdf(self, r, _c):
        it = self.tab.item(r, 2)
        if it and it.text() and os.path.exists(it.text()):
            abrir_arquivo(it.text())
