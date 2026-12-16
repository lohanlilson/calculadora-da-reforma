"""Peças de interface compartilhadas pelas abas."""
import os
import traceback

from PySide6.QtCore import QObject, QRunnable, QSortFilterProxyModel, Qt, QThreadPool, Signal, QTimer
from PySide6.QtGui import QStandardItem, QStandardItemModel
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QCompleter, QFileDialog, QFrame, QHBoxLayout,
                               QHeaderView, QLabel, QLineEdit, QMessageBox, QStyledItemDelegate, QTableView,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from . import tema
from .calculos import br, dec


# ------------------------------------------------------------------ execução em segundo plano
class _Sinais(QObject):
    ok = Signal(object)
    erro = Signal(str)


class _Tarefa(QRunnable):
    def __init__(self, fn, args, kw):
        super().__init__()
        self.fn, self.args, self.kw = fn, args, kw
        self.sinais = _Sinais()

    def run(self):
        try:
            r = self.fn(*self.args, **self.kw)
        except Exception as e:  # noqa: BLE001
            msg = str(e) or e.__class__.__name__
            if not getattr(e, "status", None) and e.__class__.__name__ not in ("ErroMotor", "ValueError"):
                traceback.print_exc()
            self.sinais.erro.emit(msg)
        else:
            self.sinais.ok.emit(r)


_vivas = set()


def em_segundo_plano(fn, *args, ao_terminar=None, ao_falhar=None, **kw):
    t = _Tarefa(fn, args, kw)
    _vivas.add(t)

    def fim(_=None):
        _vivas.discard(t)

    if ao_terminar:
        t.sinais.ok.connect(ao_terminar)
    if ao_falhar:
        t.sinais.erro.connect(ao_falhar)
    t.sinais.ok.connect(fim)
    t.sinais.erro.connect(fim)
    t.setAutoDelete(False)
    QThreadPool.globalInstance().start(t)
    return t


# ------------------------------------------------------------------ elementos visuais
def card():
    f = QFrame()
    f.setObjectName("Card")
    return f


def rotulo(texto, nome=None, quebra=False):
    l = QLabel(texto)
    if nome:
        l.setObjectName(nome)
    l.setWordWrap(quebra)
    return l


def aviso(parent, titulo, texto):
    QMessageBox.warning(parent, titulo, texto)


class Selo(QLabel):
    """Indicador de estado do motor (Iniciando / Pronto / Erro)."""

    def __init__(self):
        super().__init__("")
        self.setObjectName("Status")
        self.definir("parado")

    def definir(self, estado, dica=""):
        c = tema.atual
        txt, cor = {"parado": ("Calculadoras paradas", c["muted"]), "iniciando": ("Preparando calculadoras…", "#b45309"),
                    "pronto": ("Calculadoras prontas", c["ok"]), "erro": ("Erro nas calculadoras", c["danger"])}[estado]
        self.setText("● " + txt)
        self.setStyleSheet(f"color: {cor}; background: rgba(255,255,255,0.94);")
        self.setToolTip(dica)


# ------------------------------------------------------------------ tabela de resultados
NUM = object()


def preencher_resultado(tabela: QTableWidget, colunas, linhas, numericas=(), percentuais=()):
    tabela.clear()
    tabela.setColumnCount(len(colunas))
    tabela.setHorizontalHeaderLabels(colunas)
    tabela.setRowCount(len(linhas))
    c = tema.atual
    for r, linha in enumerate(linhas):
        for k, v in enumerate(linha):
            nome = colunas[k]
            if k in numericas:
                txt = br(v) if v not in (None, "") else "—"
            elif k in percentuais:
                txt = (br(v, 2) + "%") if v not in (None, "") else "—"
            else:
                txt = "" if v is None else str(v)
            it = QTableWidgetItem(txt)
            it.setFlags(it.flags() & ~Qt.ItemIsEditable)
            if k in numericas or k in percentuais:
                it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            if nome == "Situação":
                from PySide6.QtGui import QColor
                ok = txt in ("Calculado", "Simulado")
                it.setForeground(QColor(c["ok"] if ok else c["danger"]))
            if nome == "Observação":
                it.setToolTip(txt)
            tabela.setItem(r, k, it)
    h = tabela.horizontalHeader()
    h.setSectionResizeMode(QHeaderView.ResizeToContents)
    if "Observação" in colunas:
        h.setSectionResizeMode(colunas.index("Observação"), QHeaderView.Stretch)


def nova_tabela(editavel=False):
    t = QTableWidget()
    t.setAlternatingRowColors(True)
    t.verticalHeader().setVisible(False)
    t.setSelectionBehavior(QAbstractItemView.SelectRows)
    if not editavel:
        t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    else:
        t.setEditTriggers(QAbstractItemView.AllEditTriggers)
    return t


# ------------------------------------------------------------------ escolha com busca (cClassTrib, atividade)
class DelegadoLista(QStyledItemDelegate):
    """Editor de célula: caixa com busca por código ou descrição. opcoes: lista de (codigo, descricao)."""

    def __init__(self, parent, fornecedor):
        super().__init__(parent)
        self.fornecedor = fornecedor  # função que devolve a lista atual de opções

    def createEditor(self, parent, option, index):
        cb = QComboBox(parent)
        cb.setEditable(True)
        cb.setInsertPolicy(QComboBox.NoInsert)
        for cod, desc in self.fornecedor():
            cb.addItem(f"{cod} — {desc}", cod)
        comp = QCompleter(cb.model(), cb)
        comp.setFilterMode(Qt.MatchContains)
        comp.setCaseSensitivity(Qt.CaseInsensitive)
        comp.setCompletionMode(QCompleter.PopupCompletion)
        cb.setCompleter(comp)
        cb.view().setMinimumWidth(560)
        return cb

    def setEditorData(self, editor, index):
        atual = str(index.data(Qt.EditRole) or "")
        i = editor.findData(atual.split(" ")[0])
        if i >= 0:
            editor.setCurrentIndex(i)
        else:
            editor.setEditText(atual)

    def setModelData(self, editor, model, index):
        txt = editor.currentText().strip()
        i = editor.findText(txt)
        if i < 0 and editor.currentIndex() >= 0 and editor.itemText(editor.currentIndex()) == txt:
            i = editor.currentIndex()
        cod = editor.itemData(i) if i >= 0 else txt.split(" ")[0]
        model.setData(index, cod, Qt.EditRole)
        desc = dict(self.fornecedor()).get(cod)
        model.setData(index, f"{cod} — {desc}" if desc else cod, Qt.ToolTipRole)


def valor_celula(t: QTableWidget, r, c):
    it = t.item(r, c)
    return it.text().strip() if it else ""


# ------------------------------------------------------------------ tabela de consulta com filtro
class TabelaConsulta(QWidget):
    """Tabela somente leitura com campo de busca que filtra em todas as colunas."""
    selecionou = Signal(dict)

    def __init__(self, placeholder="Buscar por código ou descrição…"):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        topo = QHBoxLayout()
        self.busca = QLineEdit()
        self.busca.setPlaceholderText(placeholder)
        self.busca.setClearButtonEnabled(True)
        self.contagem = rotulo("", "Muted")
        topo.addWidget(self.busca, 1)
        topo.addWidget(self.contagem)
        lay.addLayout(topo)
        self.modelo = QStandardItemModel(self)
        self.proxy = QSortFilterProxyModel(self)
        self.proxy.setSourceModel(self.modelo)
        self.proxy.setFilterKeyColumn(-1)
        self.proxy.setFilterCaseSensitivity(Qt.CaseInsensitive)
        self.view = QTableView()
        self.view.setModel(self.proxy)
        self.view.setSortingEnabled(True)
        self.view.setAlternatingRowColors(True)
        self.view.verticalHeader().setVisible(False)
        self.view.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.view.setSelectionMode(QAbstractItemView.SingleSelection)
        self.view.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.view.setWordWrap(False)
        lay.addWidget(self.view, 1)
        self._registros = []
        self._timer = QTimer(self, singleShot=True, interval=180)
        self._timer.timeout.connect(self._filtrar)
        self.busca.textChanged.connect(lambda _: self._timer.start())
        self.view.selectionModel().currentRowChanged.connect(self._mudou)

    def carregar(self, colunas, registros, chaves):
        """registros: lista de dicts; chaves: campos (na ordem das colunas)."""
        self.modelo.clear()
        self.modelo.setHorizontalHeaderLabels(colunas)
        self._registros = registros
        for i, reg in enumerate(registros):
            linha = []
            for k in chaves:
                v = reg.get(k) if not callable(k) else k(reg)
                it = QStandardItem("" if v is None else str(v))
                it.setData(i, Qt.UserRole)
                linha.append(it)
            self.modelo.appendRow(linha)
        h = self.view.horizontalHeader()
        h.setSectionResizeMode(QHeaderView.Interactive)
        self.view.resizeColumnsToContents()
        for c in range(len(colunas)):
            if self.view.columnWidth(c) > 420:
                self.view.setColumnWidth(c, 420)
        h.setStretchLastSection(True)
        self.view.sortByColumn(-1, Qt.AscendingOrder)
        self._filtrar()

    def _filtrar(self):
        txt = self.busca.text().strip()
        import re
        self.proxy.setFilterRegularExpression(re.escape(txt) if txt else "")
        self.contagem.setText(f"{self.proxy.rowCount()} de {self.modelo.rowCount()}")

    def _mudou(self, atual, _ant):
        if not atual.isValid():
            return
        i = self.proxy.index(atual.row(), 0).data(Qt.UserRole)
        if i is not None and 0 <= i < len(self._registros):
            self.selecionou.emit(self._registros[i])

    def linhas_visiveis(self):
        cols = [self.modelo.headerData(c, Qt.Horizontal) for c in range(self.modelo.columnCount())]
        dados = [[self.proxy.index(r, c).data() for c in range(len(cols))] for r in range(self.proxy.rowCount())]
        return cols, dados


def escolher_salvar(parent, titulo, nome, filtro="Planilha Excel (*.xlsx)"):
    pasta = os.path.join(os.path.expanduser("~"), "Documents")
    if not os.path.isdir(pasta):
        pasta = os.path.expanduser("~")
    caminho, _ = QFileDialog.getSaveFileName(parent, titulo, os.path.join(pasta, nome), filtro)
    return caminho


def abrir_arquivo(caminho):
    from PySide6.QtCore import QUrl
    from PySide6.QtGui import QDesktopServices
    QDesktopServices.openUrl(QUrl.fromLocalFile(caminho))


def numero_ou_vazio(txt):
    try:
        return dec(txt)
    except ValueError:
        return None


# ------------------------------------------------------------------ campo com busca por nome ou código
class CampoBusca(QComboBox):
    """Caixa onde se digita parte do nome ou do código e escolhe na lista. codigo() devolve o código escolhido."""

    def __init__(self, placeholder="", largura_lista=720):
        super().__init__()
        self.setEditable(True)
        self.setInsertPolicy(QComboBox.NoInsert)
        self.setMaxVisibleItems(14)
        self.lineEdit().setPlaceholderText(placeholder)
        comp = QCompleter(self.model(), self)
        comp.setFilterMode(Qt.MatchContains)
        comp.setCaseSensitivity(Qt.CaseInsensitive)
        comp.setCompletionMode(QCompleter.PopupCompletion)
        comp.setMaxVisibleItems(14)
        comp.popup().setMinimumWidth(largura_lista)
        self.setCompleter(comp)
        self.view().setMinimumWidth(largura_lista)
        self.setMinimumContentsLength(18)
        self.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.currentIndexChanged.connect(lambda _: QTimer.singleShot(0, self._inicio_visivel))
        comp.activated.connect(lambda _: QTimer.singleShot(0, self._inicio_visivel))

    def _inicio_visivel(self):
        if self.lineEdit() and not self.lineEdit().hasFocus():
            self.lineEdit().setCursorPosition(0)
        elif self.lineEdit():
            self.lineEdit().home(False)

    def definir_opcoes(self, opcoes, manter=True):
        """opcoes: lista de (codigo, rotulo)."""
        atual = self.codigo() if manter else ""
        self.blockSignals(True)
        self.clear()
        for cod, rot in opcoes:
            self.addItem(rot, cod)
        self.setCurrentIndex(-1)
        self.blockSignals(False)
        if atual:
            self.escolher(atual)
        else:
            self.setEditText("")

    def escolher(self, codigo):
        i = self.findData(codigo)
        if i >= 0:
            self.setCurrentIndex(i)
        else:
            self.setCurrentIndex(-1)
            self.setEditText(str(codigo or ""))

    def codigo(self):
        txt = self.currentText().strip()
        if not txt:
            return ""
        i = self.findText(txt)
        if i >= 0:
            return self.itemData(i)
        if self.currentIndex() >= 0 and self.itemText(self.currentIndex()) == txt:
            return self.itemData(self.currentIndex())
        import re
        return re.sub(r"\D", "", txt.split("—")[0])

    def rotulo(self):
        return self.currentText().strip()


def cabecalho_passo(numero, titulo, dica=""):
    """Linha com o número do passo em círculo, título e uma dica curta."""
    w = QWidget()
    lay = QHBoxLayout(w)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(10)
    n = QLabel(str(numero))
    n.setObjectName("Passo")
    lay.addWidget(n, 0, Qt.AlignTop)
    col = QVBoxLayout()
    col.setSpacing(1)
    col.addWidget(rotulo(titulo, "PassoTitulo"))
    if dica:
        col.addWidget(rotulo(dica, "Dica", quebra=True))
    lay.addLayout(col, 1)
    return w


def rolavel(conteudo):
    from PySide6.QtWidgets import QScrollArea
    sa = QScrollArea()
    sa.setWidgetResizable(True)
    sa.setFrameShape(QFrame.NoFrame)
    sa.setWidget(conteudo)
    return sa
