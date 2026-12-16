"""Aba "Regime regular": simulação de CBS, IBS e IS com a calculadora oficial."""
import datetime as dt

from PySide6.QtCore import QDate, Qt, Signal
from PySide6.QtWidgets import (QComboBox, QDateEdit, QFileDialog, QGridLayout, QHBoxLayout, QLabel,
                               QLineEdit, QPushButton, QSplitter, QTableWidgetItem, QTextBrowser, QVBoxLayout,
                               QWidget)

from . import dados, motores, planilhas
from .calculos import (COLUNAS_REGIME, aliquotas_sugeridas, br, dec, linhas_regime, requisicao_regime,
                       so_digitos, tipo_codigo)
from .comum import (DelegadoLista, abrir_arquivo, aviso, card, em_segundo_plano, escolher_salvar, nova_tabela,
                    preencher_resultado, rotulo, valor_celula)

COLS_ITENS = ["NCM ou NBS", "Descrição", "cClassTrib", "Base de cálculo (R$)", "Qtd.", "Unid."]
C_COD, C_DESC, C_CCT, C_BASE, C_QTD, C_UNID = range(6)
NUM_RES = (4, 7, 9, 11, 12, 13, 14)
PCT_RES = (5, 6, 8, 10)


class AbaRegime(QWidget):
    status = Signal(str)

    def __init__(self):
        super().__init__()
        self._cct = []
        self._ufs = []
        self._resultado = None
        self._detalhes = []
        self._ultima_req = None

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(14, 14, 14, 14)
        raiz.setSpacing(10)

        # ---- cabeçalho da operação
        topo = card()
        gl = QGridLayout(topo)
        gl.setContentsMargins(14, 12, 14, 12)
        gl.setHorizontalSpacing(12)
        self.data = QDateEdit(QDate.currentDate())
        self.data.setCalendarPopup(True)
        self.data.setDisplayFormat("dd/MM/yyyy")
        self.uf = QComboBox()
        self.mun = QComboBox()
        self.mun.setEditable(True)
        self.mun.setInsertPolicy(QComboBox.NoInsert)
        self.mun.setMinimumWidth(220)
        self.cbs = QLineEdit()
        self.ibsuf = QLineEdit()
        self.ibsmun = QLineEdit()
        for w in (self.cbs, self.ibsuf, self.ibsmun):
            w.setMaximumWidth(80)
            w.setAlignment(Qt.AlignRight)
        gl.addWidget(rotulo("Data do fato gerador", "Muted"), 0, 0)
        gl.addWidget(rotulo("UF", "Muted"), 0, 1)
        gl.addWidget(rotulo("Município", "Muted"), 0, 2)
        gl.addWidget(rotulo("CBS %", "Muted"), 0, 3)
        gl.addWidget(rotulo("IBS UF %", "Muted"), 0, 4)
        gl.addWidget(rotulo("IBS Mun %", "Muted"), 0, 5)
        gl.addWidget(self.data, 1, 0)
        gl.addWidget(self.uf, 1, 1)
        gl.addWidget(self.mun, 1, 2)
        gl.addWidget(self.cbs, 1, 3)
        gl.addWidget(self.ibsuf, 1, 4)
        gl.addWidget(self.ibsmun, 1, 5)
        self.nota_aliq = rotulo("", "Muted", quebra=True)
        gl.addWidget(self.nota_aliq, 2, 0, 1, 7)
        gl.setColumnStretch(6, 1)
        raiz.addWidget(topo)

        # ---- itens
        sp = QSplitter(Qt.Vertical)
        caixa_itens = card()
        li = QVBoxLayout(caixa_itens)
        li.setContentsMargins(12, 10, 12, 10)
        barra = QHBoxLayout()
        barra.addWidget(rotulo("Itens da operação"))
        barra.addStretch(1)
        self.b_add = QPushButton("+ Item")
        self.b_del = QPushButton("− Remover")
        self.b_imp = QPushButton("Importar planilha…")
        self.b_mod = QPushButton("Modelo de planilha")
        self.b_limpar = QPushButton("Limpar")
        self.b_calc = QPushButton("Calcular")
        self.b_calc.setObjectName("Primary")
        for b in (self.b_add, self.b_del, self.b_imp, self.b_mod, self.b_limpar, self.b_calc):
            barra.addWidget(b)
        li.addLayout(barra)
        self.itens = nova_tabela(editavel=True)
        self.itens.setColumnCount(len(COLS_ITENS))
        self.itens.setHorizontalHeaderLabels(COLS_ITENS)
        self.itens.setItemDelegateForColumn(C_CCT, DelegadoLista(self.itens, lambda: self._cct))
        h = self.itens.horizontalHeader()
        h.setStretchLastSection(False)
        for c, w in ((C_COD, 120), (C_DESC, 300), (C_CCT, 150), (C_BASE, 150), (C_QTD, 70), (C_UNID, 60)):
            self.itens.setColumnWidth(c, w)
        h.setSectionResizeMode(C_DESC, h.ResizeMode.Stretch)
        li.addWidget(self.itens)
        sp.addWidget(caixa_itens)

        # ---- resultado
        caixa_res = card()
        lr = QVBoxLayout(caixa_res)
        lr.setContentsMargins(12, 10, 12, 10)
        br_ = QHBoxLayout()
        br_.addWidget(rotulo("Resultado"))
        self.kpis = QHBoxLayout()
        br_.addLayout(self.kpis)
        br_.addStretch(1)
        self.b_exp = QPushButton("Exportar Excel…")
        self.b_exp.setEnabled(False)
        br_.addWidget(self.b_exp)
        lr.addLayout(br_)
        sp2 = QSplitter(Qt.Horizontal)
        self.res = nova_tabela()
        sp2.addWidget(self.res)
        self.memoria = QTextBrowser()
        self.memoria.setPlaceholderText("Selecione um item para ver a memória de cálculo oficial.")
        sp2.addWidget(self.memoria)
        sp2.setSizes([800, 320])
        lr.addWidget(sp2)
        sp.addWidget(caixa_res)
        sp.setSizes([300, 360])
        raiz.addWidget(sp, 1)

        # ---- ligações
        self.b_add.clicked.connect(lambda: self.adicionar_item())
        self.b_del.clicked.connect(self._remover)
        self.b_limpar.clicked.connect(self._limpar)
        self.b_calc.clicked.connect(self.calcular)
        self.b_exp.clicked.connect(self._exportar)
        self.b_imp.clicked.connect(self._importar)
        self.b_mod.clicked.connect(self._modelo)
        self.uf.currentIndexChanged.connect(self._uf_mudou)
        self.data.dateChanged.connect(self._data_mudou)
        self.itens.itemChanged.connect(self._item_mudou)
        self.res.currentCellChanged.connect(lambda r, *_: self._mostrar_memoria(r))
        for _ in range(3):
            self.adicionar_item()
        self._data_mudou()

    # ------------------------------------------------------------ carga inicial (motor pronto)
    def motor_pronto(self):
        em_segundo_plano(lambda: (dados.ufs(), dados.classificacoes(self._data())),
                         ao_terminar=self._carregou, ao_falhar=lambda m: self.status.emit(m))

    def _carregou(self, r):
        ufs, ccts = r
        self._ufs = ufs
        self._definir_cct(ccts)
        self.uf.blockSignals(True)
        self.uf.clear()
        for u in ufs:
            self.uf.addItem(u["sigla"], u["sigla"])
        self.uf.setCurrentIndex(max(0, self.uf.findData("GO")))
        self.uf.blockSignals(False)
        self._uf_mudou()

    def _definir_cct(self, ccts):
        self._cct = [(c["codigo"], c.get("descricao", "")) for c in ccts]

    def _uf_mudou(self):
        sigla = self.uf.currentData()
        if not sigla:
            return
        em_segundo_plano(dados.municipios, sigla, ao_terminar=lambda l: self._municipios(l, sigla))

    def _municipios(self, lista, sigla):
        if sigla != self.uf.currentData():
            return
        self.mun.clear()
        for m in sorted(lista, key=lambda x: x["nome"]):
            self.mun.addItem(m["nome"], m["codigo"])
        capitais = {"GO": 5208707, "SP": 3550308, "RJ": 3304557, "MG": 3106200, "DF": 5300108, "BA": 2927408,
                    "PR": 4106902, "RS": 4314902, "SC": 4205407, "PE": 2611606, "CE": 2304400, "MT": 5103403,
                    "MS": 5002704, "TO": 1721000, "PA": 1501402, "AM": 1302603}
        i = self.mun.findData(capitais.get(sigla))
        self.mun.setCurrentIndex(max(0, i))
        self.mun.completer().setFilterMode(Qt.MatchContains)

    def _data(self):
        return self.data.date().toPython()

    def _data_mudou(self):
        ano = self._data().year
        sug = aliquotas_sugeridas(ano)
        usa = sug is not None
        for w in (self.cbs, self.ibsuf, self.ibsmun):
            w.setEnabled(usa)
        if usa:
            if not self.cbs.text():
                self.cbs.setText(br(sug[0], 2))
                self.ibsuf.setText(br(sug[1], 2))
                self.ibsmun.setText(br(sug[2], 2))
            self.nota_aliq.setText("A partir de 2027 a calculadora exige as alíquotas nominais. Os valores "
                                   "sugeridos são os dos exemplos oficiais — confira as alíquotas vigentes. "
                                   "O resultado sai como “Simulado”.")
        else:
            for w in (self.cbs, self.ibsuf, self.ibsmun):
                w.clear()
            self.nota_aliq.setText("Em 2026 a calculadora usa as alíquotas de referência oficiais do ano de "
                                   "teste (CBS 0,9% e IBS 0,1%).")
        if motores.regime.estado == "pronto":
            em_segundo_plano(dados.classificacoes, self._data(), ao_terminar=self._definir_cct)

    # ------------------------------------------------------------ itens
    def adicionar_item(self, valores=None):
        self.itens.blockSignals(True)
        r = self.itens.rowCount()
        self.itens.insertRow(r)
        valores = valores or [""] * len(COLS_ITENS)
        for c in range(len(COLS_ITENS)):
            it = QTableWidgetItem(str(valores[c]) if c < len(valores) else "")
            if c in (C_BASE, C_QTD):
                it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.itens.setItem(r, c, it)
        self.itens.blockSignals(False)
        if valores and valores[C_COD] and not valores[C_DESC]:
            self._buscar_descricao(r)

    def _remover(self):
        linhas = sorted({i.row() for i in self.itens.selectedIndexes()}, reverse=True)
        if not linhas and self.itens.rowCount():
            linhas = [self.itens.rowCount() - 1]
        for r in linhas:
            self.itens.removeRow(r)

    def _limpar(self):
        self.itens.setRowCount(0)
        for _ in range(3):
            self.adicionar_item()
        self.res.setRowCount(0)
        self.memoria.clear()
        self._limpar_kpis()
        self.b_exp.setEnabled(False)

    def _item_mudou(self, it):
        if it.column() == C_COD:
            self._buscar_descricao(it.row())

    def _buscar_descricao(self, r):
        cod = so_digitos(valor_celula(self.itens, r, C_COD))
        tc = tipo_codigo(cod)
        if not tc or motores.regime.estado != "pronto":
            return
        fn = dados.ncm_detalhe if tc == "ncm" else dados.nbs_detalhe

        def ok(d, r=r, cod=cod):
            if r >= self.itens.rowCount() or so_digitos(valor_celula(self.itens, r, C_COD)) != cod:
                return
            txt = (d or {}).get("subitem") or (d or {}).get("item") or (d or {}).get("subposicao") or \
                (d or {}).get("posicao") or ""
            import re
            txt = re.sub(r"<[^>]+>", "", txt)
            self.itens.blockSignals(True)
            self.itens.item(r, C_DESC).setText(txt)
            self.itens.item(r, C_DESC).setToolTip(txt)
            self.itens.blockSignals(False)

        def falhou(msg, r=r):
            if r < self.itens.rowCount():
                self.itens.blockSignals(True)
                self.itens.item(r, C_DESC).setText(f"⚠ {tc.upper()} não encontrada na data")
                self.itens.blockSignals(False)

        em_segundo_plano(fn, cod, self._data(), ao_terminar=ok, ao_falhar=falhou)

    def ler_itens(self):
        itens = []
        for r in range(self.itens.rowCount()):
            v = [valor_celula(self.itens, r, c) for c in range(len(COLS_ITENS))]
            if not any(v[c] for c in (C_COD, C_CCT, C_BASE)):
                continue
            itens.append({"codigo": v[C_COD], "descricao": v[C_DESC], "cclasstrib": v[C_CCT],
                          "base": v[C_BASE], "qtd": v[C_QTD], "unid": v[C_UNID]})
        return itens

    # ------------------------------------------------------------ cálculo
    def calcular(self):
        itens = self.ler_itens()
        aliq = None
        if aliquotas_sugeridas(self._data().year):
            try:
                aliq = tuple(dec(w.text()) for w in (self.cbs, self.ibsuf, self.ibsmun))
                if any(a is None for a in aliq):
                    raise ValueError
            except ValueError:
                return aviso(self, "Alíquotas", "Informe as alíquotas nominais de CBS, IBS UF e IBS municipal.")
        if self.mun.currentData() is None:
            return aviso(self, "Município", "Escolha o município da operação (aguarde o motor iniciar).")
        try:
            req = requisicao_regime(self._data(), self.uf.currentData(), self.mun.currentData(), itens, aliq)
        except ValueError as e:
            return aviso(self, "Verifique os itens", str(e))
        self.b_calc.setEnabled(False)
        self.b_calc.setText("Calculando…")
        self._ultima_req = (req, itens)
        em_segundo_plano(motores.regime.post, "/calculadora/observabilidade/regime-geral", req,
                         ao_terminar=lambda resp: self._mostrar(resp, itens), ao_falhar=self._falhou)

    def _falhou(self, msg):
        self.b_calc.setEnabled(True)
        self.b_calc.setText("Calcular")
        aviso(self, "Não foi possível calcular", msg)

    def _mostrar(self, resp, itens):
        self.b_calc.setEnabled(True)
        self.b_calc.setText("Calcular")
        linhas, self._detalhes, totais = linhas_regime(resp, itens)
        self._resultado = (linhas, totais)
        preencher_resultado(self.res, COLUNAS_REGIME, linhas, NUM_RES, PCT_RES)
        self._kpis(totais)
        self.b_exp.setEnabled(True)
        if linhas:
            self.res.selectRow(0)
            self._mostrar_memoria(0)
        ok = sum(1 for l in linhas if l[1] in ("Calculado", "Simulado"))
        self.status.emit(f"Regime regular: {ok} de {len(linhas)} itens calculados.")

    def _limpar_kpis(self):
        while self.kpis.count():
            w = self.kpis.takeAt(0).widget()
            if w:
                w.deleteLater()

    def _kpis(self, totais):
        self._limpar_kpis()
        for rot in ("CBS", "IBS", "IS", "Total"):
            v = totais.get(rot)
            if rot == "IS" and not dec(v or 0):
                continue
            caixa = QVBoxLayout()
            w = QWidget()
            w.setLayout(caixa)
            caixa.setContentsMargins(14, 0, 0, 0)
            caixa.setSpacing(0)
            caixa.addWidget(rotulo(rot if rot != "Total" else "CBS + IBS + IS", "KpiRot"))
            caixa.addWidget(rotulo("R$ " + br(v or 0), "Kpi"))
            self.kpis.addWidget(w)

    def _mostrar_memoria(self, r):
        if 0 <= r < len(self._detalhes):
            self.memoria.setHtml(self._detalhes[r])

    # ------------------------------------------------------------ planilhas
    def _exportar(self):
        if not self._resultado:
            return
        caminho = escolher_salvar(self, "Exportar resultado", f"CBS-IBS {self._data():%Y-%m-%d}.xlsx")
        if not caminho:
            return
        linhas, totais = self._resultado
        info = {"Data do fato gerador": self._data().strftime("%d/%m/%Y"),
                "Local": f"{self.mun.currentText()} / {self.uf.currentData()}"}
        if self.cbs.isEnabled():
            info["Alíquotas nominais"] = f"CBS {self.cbs.text()}% · IBS UF {self.ibsuf.text()}% · " \
                                         f"IBS Mun {self.ibsmun.text()}%"
        try:
            planilhas.exportar(caminho, "Regime regular - CBS IBS IS", COLUNAS_REGIME, linhas, info,
                               {f"{k} (R$)": v for k, v in totais.items() if v is not None}, NUM_RES, PCT_RES)
        except PermissionError:
            return aviso(self, "Exportar", "Feche a planilha no Excel e tente de novo.")
        abrir_arquivo(caminho)

    def _modelo(self):
        caminho = escolher_salvar(self, "Salvar modelo de planilha", "Modelo itens - regime regular.xlsx")
        if caminho:
            planilhas.salvar_modelo(caminho, planilhas.MODELO_REGIME, planilhas.EXEMPLO_REGIME,
                                    "Modelo de itens — Calculadora da Reforma (regime regular)")
            abrir_arquivo(caminho)

    def _importar(self):
        caminho, _ = QFileDialog.getOpenFileName(self, "Importar itens", "", "Planilha Excel (*.xlsx *.xlsm)")
        if not caminho:
            return
        try:
            linhas = planilhas.ler_itens(caminho, 6)
        except Exception as e:  # noqa: BLE001
            return aviso(self, "Importar", f"Não foi possível ler a planilha: {e}")
        if not linhas:
            return aviso(self, "Importar", "Nenhum item encontrado a partir da linha 2.")
        self.itens.setRowCount(0)
        for cod, cct, base, qtd, unid, desc in linhas:
            cod = so_digitos(cod)
            if len(cod) == 7:
                cod = cod.zfill(8)
            cct = so_digitos(cct).zfill(6) if so_digitos(cct) else ""
            self.adicionar_item([cod, desc, cct, base, qtd, unid])
        self.status.emit(f"{len(linhas)} itens importados de {caminho}.")

    # ------------------------------------------------------------ autoteste
    def preencher_exemplo(self):
        self.itens.setRowCount(0)
        for linha in planilhas.EXEMPLO_REGIME:
            cod, cct, base, qtd, unid, desc = linha
            self.adicionar_item([cod, desc, cct, br(base), "" if qtd is None else qtd, unid or ""])
