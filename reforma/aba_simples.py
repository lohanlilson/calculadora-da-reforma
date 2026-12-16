"""Aba "Empresa do Simples Nacional": CBS e IBS de optantes, em 3 passos, com a calculadora oficial do Simples."""
from PySide6.QtCore import QDate, Qt, Signal
from PySide6.QtWidgets import (QComboBox, QDateEdit, QFileDialog, QGridLayout, QHBoxLayout, QLineEdit, QPushButton,
                               QTableWidgetItem, QTextBrowser, QVBoxLayout, QWidget)

from . import catalogo, dados, motores, planilhas
from .calculos import COLUNAS_SIMPLES, br, dec, linhas_simples, requisicao_simples, so_digitos, tipo_codigo
from .comum import (CampoBusca, abrir_arquivo, aviso, cabecalho_passo, card, em_segundo_plano, escolher_salvar,
                    nova_tabela, preencher_resultado, rolavel, rotulo)

COLS_LISTA = ["Atividade", "Produto ou serviço", "Valor (R$)"]
NUM_RES = (4, 7, 9, 10, 11)
PCT_RES = (6, 8)
CCT_PADRAO = "000001"


class AbaSimples(QWidget):
    status = Signal(str)
    precisa_motor = Signal()

    def __init__(self):
        super().__init__()
        self._ativ = []
        self._itens = []
        self._detalhes = []
        self._resultado = None

        miolo = QWidget()
        raiz = QVBoxLayout(miolo)
        raiz.setContentsMargins(16, 14, 16, 14)
        raiz.setSpacing(12)
        raiz.addWidget(rotulo("Simule a CBS e o IBS de uma venda de empresa do Simples Nacional (a partir de 2027).",
                              "Dica", True))

        c1 = card()
        l1 = QVBoxLayout(c1)
        l1.setContentsMargins(16, 14, 16, 14)
        l1.addWidget(cabecalho_passo(1, "Dados da venda e do cliente",
                                     "As alíquotas efetivas saem da apuração do Simples do cliente no mês "
                                     "(anexo e faixa de faturamento) — a parte da CBS e a parte do IBS."))
        g = QGridLayout()
        g.setHorizontalSpacing(14)
        self.data = QDateEdit(QDate(max(QDate.currentDate().year(), 2027), 1, 1) if QDate.currentDate().year() < 2027
                              else QDate.currentDate())
        self.data.setCalendarPopup(True)
        self.data.setDisplayFormat("dd/MM/yyyy")
        self.tpdoc = QComboBox()
        self.tpdoc.addItem("NF-e (nota fiscal de venda)", "55")
        self.tpdoc.addItem("NFC-e (cupom ao consumidor)", "65")
        self.crt = QComboBox()
        self.crt.addItem("Simples Nacional", "1")
        self.crt.addItem("Simples — passou do sublimite", "2")
        self.pcbs = QLineEdit()
        self.pibs = QLineEdit()
        for w in (self.pcbs, self.pibs):
            w.setMaximumWidth(90)
            w.setAlignment(Qt.AlignRight)
            w.setPlaceholderText("0,00")
        for i, (r, w) in enumerate((("Data da venda", self.data), ("Documento", self.tpdoc),
                                    ("Regime", self.crt), ("CBS efetiva %", self.pcbs),
                                    ("IBS efetivo %", self.pibs))):
            g.addWidget(rotulo(r, "Muted"), 0, i)
            g.addWidget(w, 1, i)
        g.setColumnStretch(5, 1)
        l1.addLayout(g)
        raiz.addWidget(c1)

        c2 = card()
        l2 = QVBoxLayout(c2)
        l2.setContentsMargins(16, 14, 16, 14)
        l2.addWidget(cabecalho_passo(2, "Produtos e serviços vendidos",
                                     "Escolha a atividade do Simples, o item (opcional) e o valor."))
        f = QGridLayout()
        f.setHorizontalSpacing(10)
        self.ativ = CampoBusca("Atividade do Simples (ex.: revenda de mercadorias)", 600)
        self.prod = CampoBusca("Produto ou serviço (opcional)", 760)
        self.valor = QLineEdit()
        self.valor.setPlaceholderText("0,00")
        self.valor.setAlignment(Qt.AlignRight)
        self.valor.setMaximumWidth(140)
        self.b_add = QPushButton("+ Adicionar")
        self.b_add.setObjectName("Primary")
        f.addWidget(rotulo("Atividade", "Muted"), 0, 0)
        f.addWidget(rotulo("Produto ou serviço", "Muted"), 0, 1)
        f.addWidget(rotulo("Valor (R$)", "Muted"), 0, 2)
        f.addWidget(self.ativ, 1, 0)
        f.addWidget(self.prod, 1, 1)
        f.addWidget(self.valor, 1, 2)
        f.addWidget(self.b_add, 1, 3)
        f.setColumnStretch(0, 1)
        f.setColumnStretch(1, 1)
        l2.addLayout(f)
        self.lista = nova_tabela()
        self.lista.setColumnCount(len(COLS_LISTA))
        self.lista.setHorizontalHeaderLabels(COLS_LISTA)
        self.lista.setMinimumHeight(130)
        h = self.lista.horizontalHeader()
        h.setSectionResizeMode(0, h.ResizeMode.Stretch)
        h.setSectionResizeMode(1, h.ResizeMode.Stretch)
        self.vazio = rotulo("Nenhum item ainda.", "Dica")
        l2.addWidget(self.vazio)
        l2.addWidget(self.lista)
        b = QHBoxLayout()
        self.b_del = QPushButton("Remover item selecionado")
        self.b_imp = QPushButton("Importar de planilha…")
        self.b_mod = QPushButton("Baixar modelo de planilha")
        b.addWidget(self.b_del)
        b.addStretch(1)
        b.addWidget(self.b_imp)
        b.addWidget(self.b_mod)
        l2.addLayout(b)
        raiz.addWidget(c2)

        lc = QHBoxLayout()
        lc.addStretch(1)
        self.b_calc = QPushButton("Calcular impostos")
        self.b_calc.setObjectName("Grande")
        lc.addWidget(self.b_calc)
        lc.addStretch(1)
        raiz.addLayout(lc)

        c3 = card()
        l3 = QVBoxLayout(c3)
        l3.setContentsMargins(16, 14, 16, 14)
        l3.addWidget(cabecalho_passo(3, "Resultado", "Clique num item para ver como foi calculado."))
        topo = QHBoxLayout()
        self.total = rotulo("—", "TotalGrande")
        self.resumo = rotulo("", "Dica", True)
        self.b_exp = QPushButton("Exportar para Excel…")
        self.b_exp.setEnabled(False)
        topo.addWidget(self.total)
        topo.addSpacing(18)
        topo.addWidget(self.resumo, 1)
        topo.addWidget(self.b_exp)
        l3.addLayout(topo)
        self.res = nova_tabela()
        self.res.setMinimumHeight(150)
        l3.addWidget(self.res)
        l3.addWidget(rotulo("Como foi calculado", "Muted"))
        self.memoria = QTextBrowser()
        self.memoria.setMinimumHeight(100)
        l3.addWidget(self.memoria)
        raiz.addWidget(c3)
        raiz.addStretch(1)

        fora = QVBoxLayout(self)
        fora.setContentsMargins(0, 0, 0, 0)
        self._sa = rolavel(miolo)
        self._card_res = c3
        fora.addWidget(self._sa)

        self.b_add.clicked.connect(self._adicionar)
        self.valor.returnPressed.connect(self._adicionar)
        self.b_del.clicked.connect(self._remover)
        self.b_calc.clicked.connect(self.calcular)
        self.b_exp.clicked.connect(self._exportar)
        self.b_imp.clicked.connect(self._importar)
        self.b_mod.clicked.connect(self._modelo)
        self.data.dateChanged.connect(lambda _: self._recarregar())
        self.tpdoc.currentIndexChanged.connect(lambda _: self._opcoes_ativ())
        self.res.currentCellChanged.connect(lambda r, *_: self._memoria(r))
        self._atualizar_lista()

    def _data(self):
        return self.data.date().toPython()

    # ------------------------------------------------------------ motor
    def motores_prontos(self):
        self._recarregar()

    def _recarregar(self):
        em_segundo_plano(catalogo.produtos, self._data(),
                         ao_terminar=lambda ps: self.prod.definir_opcoes([(p["codigo"], p["rotulo"]) for p in ps]))
        if motores.simples.estado != "pronto":
            return
        em_segundo_plano(dados.atividades_simples, self._data(), ao_terminar=self._carregou,
                         ao_falhar=lambda m: self.status.emit(m))

    def _carregou(self, ativ):
        self._ativ = ativ
        self._opcoes_ativ()

    def _opcoes_ativ(self):
        doc = self.tpdoc.currentData()
        self.ativ.definir_opcoes([(a["codigo"], f"{a['codigo']} — {a['descricao']} (Anexo {a.get('rotuloAnexo', '')})")
                                  for a in self._ativ
                                  if not a.get("tpDocsAdmissiveis") or doc in a.get("tpDocsAdmissiveis")])

    # ------------------------------------------------------------ itens
    def _adicionar(self):
        at = so_digitos(self.ativ.codigo())
        if not at:
            return aviso(self, "Atividade", "Escolha a atividade do Simples na lista.")
        cod = so_digitos(self.prod.codigo())
        if self.prod.rotulo() and not tipo_codigo(cod):
            return aviso(self, "Produto ou serviço", "Escolha um item da lista ou deixe em branco.")
        try:
            base = dec(self.valor.text())
        except ValueError:
            base = None
        if not base or base <= 0:
            self.valor.setFocus()
            return aviso(self, "Valor", "Informe o valor deste item.")
        self._itens.append({"atividade": at.zfill(2), "ativ_rotulo": self.ativ.rotulo(), "codigo": cod,
                            "descricao": catalogo.descricao(cod, self._data()) if cod else "",
                            "cclasstrib": CCT_PADRAO, "base": br(base), "vis": "0"})
        self._atualizar_lista()
        self.prod.setEditText("")
        self.prod.setCurrentIndex(-1)
        self.valor.clear()
        self.valor.setFocus()

    def _atualizar_lista(self):
        self.lista.setRowCount(len(self._itens))
        for r, it in enumerate(self._itens):
            for c, v in enumerate((it.get("ativ_rotulo") or it["atividade"], it.get("descricao") or it["codigo"] or "—",
                                   it["base"])):
                cel = QTableWidgetItem(v)
                cel.setToolTip(v)
                if c == 2:
                    cel.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.lista.setItem(r, c, cel)
        self.vazio.setVisible(not self._itens)
        self.lista.setVisible(bool(self._itens))
        self.b_calc.setEnabled(bool(self._itens))

    def _remover(self):
        linhas = sorted({i.row() for i in self.lista.selectedIndexes()}, reverse=True)
        if not linhas and self._itens:
            linhas = [len(self._itens) - 1]
        for r in linhas:
            del self._itens[r]
        self._atualizar_lista()

    def ler_itens(self):
        pc, pi = self.pcbs.text().strip(), self.pibs.text().strip()
        out = []
        for it in self._itens:
            d = dict(it)
            d.setdefault("pcbs", pc)
            d.setdefault("pibs", pi)
            if not d.get("pcbs"):
                d["pcbs"] = pc
            if not d.get("pibs"):
                d["pibs"] = pi
            out.append(d)
        return out

    # ------------------------------------------------------------ cálculo
    def calcular(self):
        if motores.simples.estado != "pronto":
            self.precisa_motor.emit()
        itens = self.ler_itens()
        if itens and not all(i.get("pcbs") and i.get("pibs") for i in itens):
            return aviso(self, "Alíquotas efetivas", "Informe a CBS efetiva e o IBS efetivo do cliente (passo 1).")
        try:
            req = requisicao_simples(self._data(), self.tpdoc.currentData(), self.crt.currentData(), itens)
        except ValueError as e:
            return aviso(self, "Verifique os itens", str(e))
        self.b_calc.setEnabled(False)
        self.b_calc.setText("Calculando…")
        em_segundo_plano(motores.simples.post, "/calculadora/observabilidade/simples-nacional", req,
                         ao_terminar=lambda r: self._mostrar(r, itens), ao_falhar=self._falhou)

    def _falhou(self, msg):
        self.b_calc.setEnabled(True)
        self.b_calc.setText("Calcular impostos")
        aviso(self, "Não foi possível calcular", msg)

    def _mostrar(self, resp, itens):
        self.b_calc.setEnabled(True)
        self.b_calc.setText("Calcular impostos")
        linhas, self._detalhes, totais = linhas_simples(resp, itens)
        self._resultado = (linhas, totais)
        preencher_resultado(self.res, COLUNAS_SIMPLES, linhas, NUM_RES, PCT_RES)
        self.total.setText(f"R$ {br(totais.get('Total') or 0)}")
        erros = [l for l in linhas if l[1] not in ("Calculado", "Simulado")]
        txt = f"de CBS + IBS · CBS R$ {br(totais.get('CBS') or 0)} · IBS R$ {br(totais.get('IBS') or 0)}"
        if erros:
            txt += f"<br><span style='color:#e5484d'><b>{len(erros)} item(ns) com problema</b> — veja a coluna " \
                   "Observação.</span>"
        self.resumo.setText(txt)
        self.b_exp.setEnabled(True)
        from PySide6.QtCore import QTimer
        QTimer.singleShot(80, lambda: self._sa.ensureWidgetVisible(self._card_res, 0, 0))
        if linhas:
            self.res.selectRow(0)
            self._memoria(0)
        self.status.emit(f"Simples Nacional: {len(linhas) - len(erros)} de {len(linhas)} itens calculados.")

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
        info = {"Data da venda": self._data().strftime("%d/%m/%Y"), "Documento": self.tpdoc.currentText(),
                "Regime": self.crt.currentText()}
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
        for at, cct, cod, base, vis, pc, pi, desc in linhas:
            self._incluir(at, cct, cod, base, vis, pc, pi, desc)
        self._atualizar_lista()
        self.status.emit(f"{len(linhas)} itens importados.")

    def _incluir(self, at, cct, cod, base, vis="0", pc="", pi="", desc=""):
        at = so_digitos(at).zfill(2) if so_digitos(at) else ""
        cod = so_digitos(cod)
        if len(cod) == 7:
            cod = cod.zfill(8)
        nome = next((a["descricao"] for a in self._ativ if a["codigo"] == at), "")
        try:
            base_txt = br(dec(base))
        except (ValueError, TypeError):
            base_txt = str(base)
        self._itens.append({"atividade": at, "ativ_rotulo": f"{at} — {nome}" if nome else at, "codigo": cod,
                            "descricao": desc or (catalogo.descricao(cod, self._data()) if cod else ""),
                            "cclasstrib": so_digitos(cct).zfill(6) if so_digitos(cct) else CCT_PADRAO,
                            "base": base_txt, "vis": str(vis or "0"), "pcbs": str(pc or ""), "pibs": str(pi or "")})

    def preencher_exemplo(self):
        self._itens = []
        for at, cct, cod, base, vis, pc, pi, desc in planilhas.EXEMPLO_SIMPLES:
            self._incluir(at, cct, cod, base, vis, "", "", desc)
        self.pcbs.setText(br(planilhas.EXEMPLO_SIMPLES[0][5]))
        self.pibs.setText(br(planilhas.EXEMPLO_SIMPLES[0][6]))
        self._atualizar_lista()
