"""Aba "Simples Nacional": CBS e IBS de optantes, com a calculadora oficial do Simples."""
from PySide6.QtCore import QDate, Qt, Signal
from PySide6.QtWidgets import (QComboBox, QDateEdit, QFileDialog, QGridLayout, QHBoxLayout, QPushButton,
                               QSplitter, QTableWidgetItem, QTextBrowser, QVBoxLayout, QWidget)

from . import dados, motores, planilhas
from .calculos import COLUNAS_SIMPLES, br, dec, linhas_simples, requisicao_simples, so_digitos
from .comum import (DelegadoLista, abrir_arquivo, aviso, card, em_segundo_plano, escolher_salvar, nova_tabela,
                    preencher_resultado, rotulo, valor_celula)

COLS_ITENS = ["Atividade (cAtivSN)", "cClassTrib", "NCM ou NBS", "Receita / base (R$)", "IS (R$)",
              "CBS efetiva %", "IBS efetiva %", "Descrição"]
C_ATIV, C_CCT, C_COD, C_BASE, C_IS, C_PCBS, C_PIBS, C_DESC = range(8)
NUM_RES = (4, 7, 9, 10, 11)
PCT_RES = (6, 8)


class AbaSimples(QWidget):
    status = Signal(str)
    precisa_motor = Signal()

    def __init__(self):
        super().__init__()
        self._ativ = []
        self._cct = []
        self._detalhes = []
        self._resultado = None
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(14, 14, 14, 14)
        raiz.setSpacing(10)

        topo = card()
        gl = QGridLayout(topo)
        gl.setContentsMargins(14, 12, 14, 12)
        gl.setHorizontalSpacing(12)
        self.data = QDateEdit(QDate(max(QDate.currentDate().year(), 2027), 1, 1))
        self.data.setCalendarPopup(True)
        self.data.setDisplayFormat("dd/MM/yyyy")
        self.tpdoc = QComboBox()
        self.tpdoc.addItem("55 — NF-e", "55")
        self.tpdoc.addItem("65 — NFC-e", "65")
        self.crt = QComboBox()
        self.crt.addItem("1 — Simples Nacional", "1")
        self.crt.addItem("2 — Simples, excesso de sublimite", "2")
        for i, (r, w) in enumerate((("Data do fato gerador", self.data), ("Documento", self.tpdoc),
                                    ("Regime do emitente (CRT)", self.crt))):
            gl.addWidget(rotulo(r, "Muted"), 0, i)
            gl.addWidget(w, 1, i)
        gl.addWidget(rotulo("As alíquotas efetivas de CBS e IBS do Simples (pCBSSN / pIBSSN) vêm da apuração do "
                            "cliente no período (anexo e faixa de receita). A calculadora oficial aplica as regras "
                            "da NT 2026.005 sobre elas. O IBS/CBS do Simples começa em 2027.", "Muted", True),
                     2, 0, 1, 4)
        gl.setColumnStretch(3, 1)
        raiz.addWidget(topo)

        sp = QSplitter(Qt.Vertical)
        caixa = card()
        li = QVBoxLayout(caixa)
        li.setContentsMargins(12, 10, 12, 10)
        barra = QHBoxLayout()
        barra.addWidget(rotulo("Itens"))
        barra.addStretch(1)
        self.b_add = QPushButton("+ Item")
        self.b_del = QPushButton("− Remover")
        self.b_imp = QPushButton("Importar planilha…")
        self.b_mod = QPushButton("Modelo de planilha")
        self.b_calc = QPushButton("Calcular")
        self.b_calc.setObjectName("Primary")
        for b in (self.b_add, self.b_del, self.b_imp, self.b_mod, self.b_calc):
            barra.addWidget(b)
        li.addLayout(barra)
        self.itens = nova_tabela(editavel=True)
        self.itens.setColumnCount(len(COLS_ITENS))
        self.itens.setHorizontalHeaderLabels(COLS_ITENS)
        self.itens.setItemDelegateForColumn(C_ATIV, DelegadoLista(self.itens, self._ativ_doc))
        self.itens.setItemDelegateForColumn(C_CCT, DelegadoLista(self.itens, lambda: self._cct))
        for c, w in ((C_ATIV, 150), (C_CCT, 120), (C_COD, 110), (C_BASE, 140), (C_IS, 80), (C_PCBS, 105),
                     (C_PIBS, 105)):
            self.itens.setColumnWidth(c, w)
        self.itens.horizontalHeader().setStretchLastSection(True)
        li.addWidget(self.itens)
        sp.addWidget(caixa)

        caixa_r = card()
        lr = QVBoxLayout(caixa_r)
        lr.setContentsMargins(12, 10, 12, 10)
        bar2 = QHBoxLayout()
        bar2.addWidget(rotulo("Resultado"))
        self.resumo = rotulo("", "Kpi")
        bar2.addSpacing(14)
        bar2.addWidget(self.resumo)
        bar2.addStretch(1)
        self.b_exp = QPushButton("Exportar Excel…")
        self.b_exp.setEnabled(False)
        bar2.addWidget(self.b_exp)
        lr.addLayout(bar2)
        sp2 = QSplitter(Qt.Horizontal)
        self.res = nova_tabela()
        self.memoria = QTextBrowser()
        self.memoria.setPlaceholderText("Selecione um item para ver a memória de cálculo.")
        sp2.addWidget(self.res)
        sp2.addWidget(self.memoria)
        sp2.setSizes([800, 320])
        lr.addWidget(sp2)
        sp.addWidget(caixa_r)
        sp.setSizes([280, 360])
        raiz.addWidget(sp, 1)

        self.b_add.clicked.connect(lambda: self.adicionar_item())
        self.b_del.clicked.connect(self._remover)
        self.b_calc.clicked.connect(self.calcular)
        self.b_exp.clicked.connect(self._exportar)
        self.b_imp.clicked.connect(self._importar)
        self.b_mod.clicked.connect(self._modelo)
        self.data.dateChanged.connect(lambda _: self._recarregar())
        self.res.currentCellChanged.connect(lambda r, *_: self._memoria(r))
        for _ in range(2):
            self.adicionar_item()

    def _data(self):
        return self.data.date().toPython()

    def _ativ_doc(self):
        doc = self.tpdoc.currentData()
        return [(a["codigo"], f"{a['descricao']} (Anexo {a.get('rotuloAnexo', '')})") for a in self._ativ
                if not a.get("tpDocsAdmissiveis") or doc in a.get("tpDocsAdmissiveis")]

    # ------------------------------------------------------------ motor
    def motores_prontos(self):
        self._recarregar()

    def _recarregar(self):
        if motores.simples.estado != "pronto" or motores.regime.estado != "pronto":
            return
        d = self._data()
        em_segundo_plano(lambda: (dados.atividades_simples(d), dados.classificacoes(d)),
                         ao_terminar=self._carregou, ao_falhar=lambda m: self.status.emit(m))

    def _carregou(self, r):
        ativ, ccts = r
        self._ativ = ativ
        self._cct = [(c["codigo"], c.get("descricao", "")) for c in ccts]

    # ------------------------------------------------------------ itens
    def adicionar_item(self, valores=None):
        r = self.itens.rowCount()
        self.itens.insertRow(r)
        valores = valores or [""] * len(COLS_ITENS)
        for c in range(len(COLS_ITENS)):
            it = QTableWidgetItem(str(valores[c]) if c < len(valores) else "")
            if c in (C_BASE, C_IS, C_PCBS, C_PIBS):
                it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.itens.setItem(r, c, it)

    def _remover(self):
        linhas = sorted({i.row() for i in self.itens.selectedIndexes()}, reverse=True)
        if not linhas and self.itens.rowCount():
            linhas = [self.itens.rowCount() - 1]
        for r in linhas:
            self.itens.removeRow(r)

    def ler_itens(self):
        out = []
        for r in range(self.itens.rowCount()):
            v = [valor_celula(self.itens, r, c) for c in range(len(COLS_ITENS))]
            if not any(v[c] for c in (C_ATIV, C_CCT, C_BASE)):
                continue
            out.append({"atividade": v[C_ATIV], "cclasstrib": v[C_CCT], "codigo": v[C_COD], "base": v[C_BASE],
                        "vis": v[C_IS], "pcbs": v[C_PCBS], "pibs": v[C_PIBS], "descricao": v[C_DESC]})
        return out

    # ------------------------------------------------------------ cálculo
    def calcular(self):
        if motores.simples.estado != "pronto":
            self.precisa_motor.emit()
        try:
            req = requisicao_simples(self._data(), self.tpdoc.currentData(), self.crt.currentData(),
                                     self.ler_itens())
        except ValueError as e:
            return aviso(self, "Verifique os itens", str(e))
        itens = self.ler_itens()
        self.b_calc.setEnabled(False)
        self.b_calc.setText("Calculando…")
        em_segundo_plano(motores.simples.post, "/calculadora/observabilidade/simples-nacional", req,
                         ao_terminar=lambda r: self._mostrar(r, itens), ao_falhar=self._falhou)

    def _falhou(self, msg):
        self.b_calc.setEnabled(True)
        self.b_calc.setText("Calcular")
        aviso(self, "Não foi possível calcular", msg)

    def _mostrar(self, resp, itens):
        self.b_calc.setEnabled(True)
        self.b_calc.setText("Calcular")
        linhas, self._detalhes, totais = linhas_simples(resp, itens)
        self._resultado = (linhas, totais)
        preencher_resultado(self.res, COLUNAS_SIMPLES, linhas, NUM_RES, PCT_RES)
        self.resumo.setText(f"CBS R$ {br(totais.get('CBS') or 0)}   ·   IBS R$ {br(totais.get('IBS') or 0)}   ·   "
                            f"Total R$ {br(totais.get('Total') or 0)}")
        self.b_exp.setEnabled(True)
        if linhas:
            self.res.selectRow(0)
            self._memoria(0)
        ok = sum(1 for l in linhas if l[1] in ("Calculado", "Simulado"))
        self.status.emit(f"Simples Nacional: {ok} de {len(linhas)} itens calculados.")

    def _memoria(self, r):
        if 0 <= r < len(self._detalhes):
            self.memoria.setHtml(self._detalhes[r])

    # ------------------------------------------------------------ planilhas
    def _exportar(self):
        if not self._resultado:
            return
        caminho = escolher_salvar(self, "Exportar resultado", f"Simples CBS-IBS {self._data():%Y-%m-%d}.xlsx")
        if not caminho:
            return
        linhas, totais = self._resultado
        info = {"Data do fato gerador": self._data().strftime("%d/%m/%Y"), "Documento": self.tpdoc.currentText(),
                "CRT": self.crt.currentText()}
        try:
            planilhas.exportar(caminho, "Simples Nacional - CBS IBS", COLUNAS_SIMPLES, linhas, info,
                               {f"{k} (R$)": v for k, v in totais.items() if v is not None}, NUM_RES, PCT_RES)
        except PermissionError:
            return aviso(self, "Exportar", "Feche a planilha no Excel e tente de novo.")
        abrir_arquivo(caminho)

    def _modelo(self):
        caminho = escolher_salvar(self, "Salvar modelo de planilha", "Modelo itens - Simples Nacional.xlsx")
        if caminho:
            planilhas.salvar_modelo(caminho, planilhas.MODELO_SIMPLES, planilhas.EXEMPLO_SIMPLES,
                                    "Modelo de itens — Calculadora da Reforma (Simples Nacional)")
            abrir_arquivo(caminho)

    def _importar(self):
        caminho, _ = QFileDialog.getOpenFileName(self, "Importar itens", "", "Planilha Excel (*.xlsx *.xlsm)")
        if not caminho:
            return
        try:
            linhas = planilhas.ler_itens(caminho, 8)
        except Exception as e:  # noqa: BLE001
            return aviso(self, "Importar", f"Não foi possível ler a planilha: {e}")
        if not linhas:
            return aviso(self, "Importar", "Nenhum item encontrado a partir da linha 2.")
        self.itens.setRowCount(0)
        for at, cct, cod, base, vis, pc, pi, desc in linhas:
            at = so_digitos(at).zfill(2) if so_digitos(at) else ""
            cct = so_digitos(cct).zfill(6) if so_digitos(cct) else ""
            cod = so_digitos(cod)
            if len(cod) == 7:
                cod = cod.zfill(8)
            self.adicionar_item([at, cct, cod, base, vis, pc, pi, desc])
        self.status.emit(f"{len(linhas)} itens importados.")

    def preencher_exemplo(self):
        self.itens.setRowCount(0)
        for at, cct, cod, base, vis, pc, pi, desc in planilhas.EXEMPLO_SIMPLES:
            self.adicionar_item([at, cct, cod, br(base), br(vis), br(pc), br(pi), desc])
