"""Aba "Empresa do regime normal": CBS, IBS e IS de uma venda, em 3 passos, com a calculadora oficial."""
import html

from PySide6.QtCore import QDate, Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDateEdit, QFileDialog, QGridLayout, QHBoxLayout, QLabel,
                               QLineEdit, QPushButton, QTableWidgetItem, QTextBrowser, QVBoxLayout, QWidget)

from . import catalogo, dados, motores, planilhas
from .calculos import (COLUNAS_REGIME, aliquotas_sugeridas, br, dec, linhas_regime, requisicao_regime,
                       so_digitos, tipo_codigo)
from .comum import (CampoBusca, abrir_arquivo, aviso, cabecalho_passo, card, em_segundo_plano, escolher_salvar,
                    nova_tabela, preencher_resultado, rolavel, rotulo)

COLS_LISTA = ["Produto ou serviço", "Classificação tributária", "Valor (R$)", "Qtd."]
COLS_SIMPLES = ["Produto ou serviço", "Valor (R$)", "CBS (R$)", "IBS (R$)", "Impostos do item (R$)", "Situação",
                "Observação"]
NUM_RES = (4, 7, 9, 11, 12, 13, 14)
PCT_RES = (5, 6, 8, 10)
CCT_PADRAO = "000001"


class AbaRegime(QWidget):
    status = Signal(str)

    def __init__(self):
        super().__init__()
        self._itens = []          # dicts: codigo, descricao, cclasstrib, cct_desc, base, qtd, unid
        self._cct = {}            # código -> registro da classificação
        self._resultado = None
        self._detalhes = []

        miolo = QWidget()
        raiz = QVBoxLayout(miolo)
        raiz.setContentsMargins(16, 14, 16, 14)
        raiz.setSpacing(12)
        raiz.addWidget(rotulo("Simule quanto de CBS e IBS (os novos tributos que substituem PIS, Cofins, ICMS e ISS) "
                              "incide numa venda de uma empresa do regime normal (Lucro Real ou Presumido).",
                              "Dica", True))

        # ---------------- passo 1
        c1 = card()
        l1 = QVBoxLayout(c1)
        l1.setContentsMargins(16, 14, 16, 14)
        l1.addWidget(cabecalho_passo(1, "Dados da venda", "Quando e onde a venda acontece."))
        g = QGridLayout()
        g.setHorizontalSpacing(14)
        self.data = QDateEdit(QDate.currentDate())
        self.data.setCalendarPopup(True)
        self.data.setDisplayFormat("dd/MM/yyyy")
        self.uf = QComboBox()
        self.mun = CampoBusca("Digite o nome da cidade", 320)
        g.addWidget(rotulo("Data da venda", "Muted"), 0, 0)
        g.addWidget(rotulo("Estado", "Muted"), 0, 1)
        g.addWidget(rotulo("Cidade", "Muted"), 0, 2)
        g.addWidget(self.data, 1, 0)
        g.addWidget(self.uf, 1, 1)
        g.addWidget(self.mun, 1, 2)
        g.setColumnStretch(2, 1)
        l1.addLayout(g)
        self.caixa_aliq = QWidget()
        la = QHBoxLayout(self.caixa_aliq)
        la.setContentsMargins(0, 6, 0, 0)
        self.cbs, self.ibsuf, self.ibsmun = QLineEdit(), QLineEdit(), QLineEdit()
        for rot, w in (("Alíquota CBS %", self.cbs), ("IBS estadual %", self.ibsuf), ("IBS municipal %", self.ibsmun)):
            w.setMaximumWidth(80)
            w.setAlignment(Qt.AlignRight)
            la.addWidget(rotulo(rot, "Muted"))
            la.addWidget(w)
            la.addSpacing(8)
        la.addStretch(1)
        l1.addWidget(self.caixa_aliq)
        self.nota_aliq = rotulo("", "Dica", True)
        l1.addWidget(self.nota_aliq)
        raiz.addWidget(c1)

        # ---------------- passo 2
        c2 = card()
        l2 = QVBoxLayout(c2)
        l2.setContentsMargins(16, 14, 16, 14)
        l2.addWidget(cabecalho_passo(2, "Produtos e serviços vendidos",
                                     "Procure pelo nome ou pelo código (NCM para produto, NBS para serviço), "
                                     "informe o valor e clique em Adicionar."))
        f = QGridLayout()
        f.setHorizontalSpacing(10)
        self.prod = CampoBusca("Ex.: arroz, notebook, consulta médica, 8471.30.12…", 760)
        self.classif = CampoBusca("Classificação tributária", 640)
        self.valor = QLineEdit()
        self.valor.setPlaceholderText("0,00")
        self.valor.setAlignment(Qt.AlignRight)
        self.valor.setMaximumWidth(140)
        self.qtd = QLineEdit()
        self.qtd.setPlaceholderText("opcional")
        self.qtd.setMaximumWidth(90)
        self.b_add = QPushButton("+ Adicionar")
        self.b_add.setObjectName("Primary")
        f.addWidget(rotulo("Produto ou serviço", "Muted"), 0, 0)
        f.addWidget(rotulo("Valor da venda (R$)", "Muted"), 0, 1)
        f.addWidget(rotulo("Quantidade", "Muted"), 0, 2)
        f.addWidget(self.prod, 1, 0)
        f.addWidget(self.valor, 1, 1)
        f.addWidget(self.qtd, 1, 2)
        f.addWidget(self.b_add, 1, 3)
        f.addWidget(rotulo("Classificação tributária (deixe “tributação integral” se a venda não tiver benefício)",
                           "Muted"), 2, 0, 1, 4)
        f.addWidget(self.classif, 3, 0, 1, 4)
        f.setColumnStretch(0, 1)
        l2.addLayout(f)
        self.sugestao = QLabel()
        self.sugestao.setObjectName("Sugestao")
        self.sugestao.setWordWrap(True)
        self.sugestao.setVisible(False)
        self.sugestao.setTextInteractionFlags(Qt.TextBrowserInteraction)
        l2.addWidget(self.sugestao)

        self.lista = nova_tabela()
        self.lista.setColumnCount(len(COLS_LISTA))
        self.lista.setHorizontalHeaderLabels(COLS_LISTA)
        self.lista.setMinimumHeight(150)
        h = self.lista.horizontalHeader()
        h.setSectionResizeMode(0, h.ResizeMode.Stretch)
        h.setSectionResizeMode(1, h.ResizeMode.Stretch)
        self.vazio = rotulo("Nenhum item ainda. Adicione acima ou importe uma planilha.", "Dica")
        l2.addWidget(self.vazio)
        l2.addWidget(self.lista)
        b = QHBoxLayout()
        self.b_del = QPushButton("Remover item selecionado")
        self.b_limpar = QPushButton("Limpar tudo")
        self.b_imp = QPushButton("Importar de planilha…")
        self.b_mod = QPushButton("Baixar modelo de planilha")
        for w in (self.b_del, self.b_limpar):
            b.addWidget(w)
        b.addStretch(1)
        for w in (self.b_imp, self.b_mod):
            b.addWidget(w)
        l2.addLayout(b)
        raiz.addWidget(c2)

        linha_calc = QHBoxLayout()
        linha_calc.addStretch(1)
        self.b_calc = QPushButton("Calcular impostos")
        self.b_calc.setObjectName("Grande")
        linha_calc.addWidget(self.b_calc)
        linha_calc.addStretch(1)
        raiz.addLayout(linha_calc)

        # ---------------- passo 3
        c3 = card()
        l3 = QVBoxLayout(c3)
        l3.setContentsMargins(16, 14, 16, 14)
        l3.addWidget(cabecalho_passo(3, "Resultado", "Clique num item para ver como a Receita calculou."))
        topo = QHBoxLayout()
        self.total = rotulo("—", "TotalGrande")
        topo.addWidget(self.total)
        topo.addSpacing(18)
        self.resumo = rotulo("", "Dica", True)
        topo.addWidget(self.resumo, 1)
        self.detalhado = QCheckBox("Mostrar alíquotas e reduções")
        self.b_exp = QPushButton("Exportar para Excel…")
        self.b_exp.setEnabled(False)
        topo.addWidget(self.detalhado)
        topo.addWidget(self.b_exp)
        l3.addLayout(topo)
        self.res = nova_tabela()
        self.res.setMinimumHeight(170)
        l3.addWidget(self.res)
        l3.addWidget(rotulo("Como foi calculado", "Muted"))
        self.memoria = QTextBrowser()
        self.memoria.setMinimumHeight(110)
        self.memoria.setPlaceholderText("Calcule e clique num item para ver a explicação oficial.")
        l3.addWidget(self.memoria)
        raiz.addWidget(c3)
        raiz.addStretch(1)

        fora = QVBoxLayout(self)
        fora.setContentsMargins(0, 0, 0, 0)
        self._sa = rolavel(miolo)
        self._card_res = c3
        fora.addWidget(self._sa)

        # ---------------- ligações
        self.b_add.clicked.connect(self._adicionar)
        self.valor.returnPressed.connect(self._adicionar)
        self.qtd.returnPressed.connect(self._adicionar)
        self.b_del.clicked.connect(self._remover)
        self.b_limpar.clicked.connect(self._limpar)
        self.b_calc.clicked.connect(self.calcular)
        self.b_exp.clicked.connect(self._exportar)
        self.b_imp.clicked.connect(self._importar)
        self.b_mod.clicked.connect(self._modelo)
        self.uf.currentIndexChanged.connect(self._uf_mudou)
        self.data.dateChanged.connect(self._data_mudou)
        self.prod.currentIndexChanged.connect(self._produto_mudou)
        self.sugestao.linkActivated.connect(lambda cod: self.classif.escolher(cod))
        self.res.currentCellChanged.connect(lambda r, *_: self._mostrar_memoria(r))
        self.detalhado.toggled.connect(lambda _: self._preencher_resultado())
        self._data_mudou()
        self._atualizar_lista()

    # ------------------------------------------------------------ carga (motor pronto)
    def motor_pronto(self):
        em_segundo_plano(lambda: (dados.ufs(), dados.classificacoes(self._data())),
                         ao_terminar=self._carregou, ao_falhar=lambda m: self.status.emit(m))
        self._carregar_produtos()

    def _carregou(self, r):
        ufs, ccts = r
        self._definir_cct(ccts)
        self.uf.blockSignals(True)
        self.uf.clear()
        for u in ufs:
            self.uf.addItem(f"{u['sigla']} — {u['nome'].title()}", u["sigla"])
        self.uf.setCurrentIndex(max(0, self.uf.findData("GO")))
        self.uf.blockSignals(False)
        self._uf_mudou()

    def _definir_cct(self, ccts):
        self._cct = {c["codigo"]: c for c in ccts}
        opcoes = []
        for c in ccts:
            red = dec(c.get("percentualReducaoCbs") or 0) or 0
            extra = f" — redução de {br(red, 0)}%" if red else ""
            opcoes.append((c["codigo"], f"{c['codigo']} — {c.get('descricao', '')}{extra}"))
        self.classif.definir_opcoes(opcoes)
        if not self.classif.codigo():
            self.classif.escolher(CCT_PADRAO)

    def _carregar_produtos(self):
        em_segundo_plano(catalogo.produtos, self._data(),
                         ao_terminar=lambda ps: self.prod.definir_opcoes([(p["codigo"], p["rotulo"]) for p in ps]))

    def _uf_mudou(self):
        sigla = self.uf.currentData()
        if sigla:
            em_segundo_plano(dados.municipios, sigla, ao_terminar=lambda l, s=sigla: self._municipios(l, s))

    def _municipios(self, lista, sigla):
        if sigla != self.uf.currentData():
            return
        self.mun.definir_opcoes([(m["codigo"], m["nome"].title()) for m in sorted(lista, key=lambda x: x["nome"])],
                                manter=False)
        capitais = {"GO": 5208707, "SP": 3550308, "RJ": 3304557, "MG": 3106200, "DF": 5300108, "BA": 2927408,
                    "PR": 4106902, "RS": 4314902, "SC": 4205407, "PE": 2611606, "CE": 2304400, "MT": 5103403,
                    "MS": 5002704, "TO": 1721000, "PA": 1501402, "AM": 1302603}
        self.mun.escolher(capitais.get(sigla, lista[0]["codigo"] if lista else ""))

    def _data(self):
        return self.data.date().toPython()

    def _data_mudou(self):
        sug = aliquotas_sugeridas(self._data().year)
        self.caixa_aliq.setVisible(sug is not None)
        if sug is not None:
            if not self.cbs.text():
                self.cbs.setText(br(sug[0], 2))
                self.ibsuf.setText(br(sug[1], 2))
                self.ibsmun.setText(br(sug[2], 2))
            self.nota_aliq.setText("A partir de 2027 a calculadora oficial pede as alíquotas. Já deixamos os valores "
                                   "dos exemplos da Receita — confira as alíquotas vigentes antes de usar o resultado.")
        else:
            self.nota_aliq.setText("Em 2026 (ano de teste) a calculadora usa sozinha as alíquotas oficiais: "
                                   "CBS 0,9% e IBS 0,1%.")
        if motores.regime.estado == "pronto":
            em_segundo_plano(dados.classificacoes, self._data(), ao_terminar=self._definir_cct)

    # ------------------------------------------------------------ itens
    def _produto_mudou(self, _i=None):
        cod = self.prod.codigo()
        if not tipo_codigo(cod):
            self.sugestao.setVisible(False)
            return
        sug = catalogo.sugestoes(cod, self._data())
        if not sug:
            self.sugestao.setVisible(False)
            return
        partes = []
        for cct, desc in sug[:6]:
            reg = self._cct.get(cct) or {}
            red = dec(reg.get("percentualReducaoCbs") or 0) or 0
            extra = f" (redução de {br(red, 0)}%)" if red else ""
            partes.append(f"<a href='{cct}'>{cct}</a> {html.escape(desc)}{extra}")
        self.sugestao.setText("<b>Este item pode ter tratamento diferenciado</b> — se a venda se encaixar, clique "
                              "no código para usar:<br>" + "<br>".join(partes))
        self.sugestao.setVisible(True)

    def _adicionar(self):
        cod = so_digitos(self.prod.codigo())
        if self.prod.rotulo() and not tipo_codigo(cod):
            return aviso(self, "Produto ou serviço", "Escolha um item da lista (ou digite um NCM com 8 dígitos ou "
                                                     "uma NBS com 9 dígitos).")
        try:
            base = dec(self.valor.text())
        except ValueError:
            base = None
        if not base or base <= 0:
            self.valor.setFocus()
            return aviso(self, "Valor", "Informe o valor da venda deste item.")
        cct = so_digitos(self.classif.codigo()) or CCT_PADRAO
        if len(cct) != 6:
            return aviso(self, "Classificação", "Escolha a classificação tributária na lista.")
        desc = catalogo.descricao(cod, self._data()) if cod else "(sem NCM/NBS)"
        rot_cct = (self._cct.get(cct) or {}).get("descricao", "")
        self._itens.append({"codigo": cod, "descricao": desc, "cclasstrib": cct, "cct_desc": rot_cct,
                            "base": br(base), "qtd": self.qtd.text().strip(), "unid": "UN"})
        self._atualizar_lista()
        self.prod.setEditText("")
        self.prod.setCurrentIndex(-1)
        self.valor.clear()
        self.qtd.clear()
        self.classif.escolher(CCT_PADRAO)
        self.sugestao.setVisible(False)
        self.prod.setFocus()

    def _atualizar_lista(self):
        self.lista.setRowCount(len(self._itens))
        for r, it in enumerate(self._itens):
            from .catalogo import fmt_nbs, fmt_ncm
            cod = it["codigo"]
            fc = fmt_ncm(cod) if len(cod) == 8 else fmt_nbs(cod) if len(cod) == 9 else ""
            vals = [f"{fc}  {it['descricao']}".strip(), f"{it['cclasstrib']} — {it.get('cct_desc', '')}",
                    it["base"], it["qtd"]]
            for c, v in enumerate(vals):
                cel = QTableWidgetItem(v)
                cel.setToolTip(v)
                if c >= 2:
                    cel.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.lista.setItem(r, c, cel)
        vazio = not self._itens
        self.vazio.setVisible(vazio)
        self.lista.setVisible(not vazio)
        self.b_calc.setEnabled(not vazio)

    def _remover(self):
        linhas = sorted({i.row() for i in self.lista.selectedIndexes()}, reverse=True)
        if not linhas and self._itens:
            linhas = [len(self._itens) - 1]
        for r in linhas:
            del self._itens[r]
        self._atualizar_lista()

    def _limpar(self):
        self._itens = []
        self._atualizar_lista()
        self.res.setRowCount(0)
        self.res.setColumnCount(0)
        self.memoria.clear()
        self.total.setText("—")
        self.resumo.setText("")
        self.b_exp.setEnabled(False)
        self._resultado = None

    def ler_itens(self):
        return list(self._itens)

    # ------------------------------------------------------------ cálculo
    def calcular(self):
        if not self._itens:
            return aviso(self, "Itens", "Adicione pelo menos um produto ou serviço.")
        aliq = None
        if aliquotas_sugeridas(self._data().year):
            try:
                aliq = tuple(dec(w.text()) for w in (self.cbs, self.ibsuf, self.ibsmun))
                if any(a is None for a in aliq):
                    raise ValueError
            except ValueError:
                return aviso(self, "Alíquotas", "Informe as alíquotas de CBS, IBS estadual e IBS municipal.")
        mun = self.mun.codigo()
        if not mun:
            return aviso(self, "Cidade", "Escolha a cidade da venda.")
        try:
            req = requisicao_regime(self._data(), self.uf.currentData(), mun, self._itens, aliq)
        except ValueError as e:
            return aviso(self, "Verifique os itens", str(e))
        self.b_calc.setEnabled(False)
        self.b_calc.setText("Calculando…")
        itens = list(self._itens)
        em_segundo_plano(motores.regime.post, "/calculadora/observabilidade/regime-geral", req,
                         ao_terminar=lambda resp: self._mostrar(resp, itens), ao_falhar=self._falhou)

    def _falhou(self, msg):
        self.b_calc.setEnabled(True)
        self.b_calc.setText("Calcular impostos")
        aviso(self, "Não foi possível calcular", msg)

    def _mostrar(self, resp, itens):
        self.b_calc.setEnabled(True)
        self.b_calc.setText("Calcular impostos")
        linhas, self._detalhes, totais = linhas_regime(resp, itens)
        self._resultado = (linhas, totais, itens)
        self._preencher_resultado()
        vbase = sum((dec(i["base"]) or 0) for i in itens)
        self.total.setText(f"R$ {br(totais.get('Total') or 0)}")
        partes = [f"de impostos sobre R$ {br(vbase)} em vendas", f"CBS R$ {br(totais.get('CBS') or 0)}",
                  f"IBS R$ {br(totais.get('IBS') or 0)}"]
        if dec(totais.get("IS") or 0):
            partes.append(f"Imposto Seletivo R$ {br(totais['IS'])}")
        erros = [l for l in linhas if l[1] not in ("Calculado", "Simulado")]
        txt = " · ".join(partes)
        if erros:
            txt += f"<br><span style='color:#e5484d'><b>{len(erros)} item(ns) com problema</b> — veja a coluna " \
                   "Observação.</span>"
        self.resumo.setText(txt)
        self.b_exp.setEnabled(True)
        from PySide6.QtCore import QTimer
        QTimer.singleShot(80, lambda: self._sa.ensureWidgetVisible(self._card_res, 0, 0))
        if linhas:
            self.res.selectRow(0)
            self._mostrar_memoria(0)
        self.status.emit(f"{len(linhas) - len(erros)} de {len(linhas)} itens calculados.")

    def _preencher_resultado(self):
        if not self._resultado:
            return
        linhas, _, itens = self._resultado
        if self.detalhado.isChecked():
            preencher_resultado(self.res, COLUNAS_REGIME, linhas, NUM_RES, PCT_RES)
            return
        simples = []
        for l in linhas:
            it = itens[l[0] - 1] if l[0] and l[0] - 1 < len(itens) else {}
            nome = it.get("descricao") or it.get("codigo") or f"Item {l[0]}"
            simples.append([nome, l[4], l[7], l[12], l[14], l[1], l[15]])
        preencher_resultado(self.res, COLS_SIMPLES, simples, (1, 2, 3, 4))
        self.res.horizontalHeader().setSectionResizeMode(0, self.res.horizontalHeader().ResizeMode.Stretch)
        self.res.horizontalHeader().setSectionResizeMode(6, self.res.horizontalHeader().ResizeMode.Interactive)
        self.res.setColumnWidth(6, 220)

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
        linhas, totais, itens = self._resultado
        info = {"Data da venda": self._data().strftime("%d/%m/%Y"),
                "Local": f"{self.mun.rotulo()} / {self.uf.currentData()}"}
        if self.caixa_aliq.isVisible():
            info["Alíquotas"] = f"CBS {self.cbs.text()}% · IBS UF {self.ibsuf.text()}% · IBS Mun {self.ibsmun.text()}%"
        cols = ["Descrição"] + COLUNAS_REGIME
        dados_ = [[(itens[l[0] - 1].get("descricao") if l[0] and l[0] - 1 < len(itens) else "")] + l for l in linhas]
        try:
            planilhas.exportar(caminho, "Regime regular - CBS IBS IS", cols, dados_, info,
                               {f"{k} (R$)": v for k, v in totais.items() if v is not None},
                               tuple(i + 1 for i in NUM_RES), tuple(i + 1 for i in PCT_RES))
        except PermissionError:
            return aviso(self, "Exportar", "Feche a planilha no Excel e tente de novo.")
        abrir_arquivo(caminho)

    def _modelo(self):
        caminho = escolher_salvar(self, "Salvar modelo de planilha", "Modelo itens - regime normal.xlsx")
        if caminho:
            planilhas.salvar_modelo(caminho, planilhas.MODELO_REGIME, planilhas.EXEMPLO_REGIME,
                                    "Modelo de itens — Calculadora da Reforma (regime normal)")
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
        for cod, cct, base, qtd, unid, desc in linhas:
            self._incluir(cod, cct, base, qtd, unid, desc)
        self._atualizar_lista()
        self.status.emit(f"{len(linhas)} itens importados.")

    def _incluir(self, cod, cct, base, qtd="", unid="", desc=""):
        cod = so_digitos(cod)
        if len(cod) == 7:
            cod = cod.zfill(8)
        cct = so_digitos(cct).zfill(6) if so_digitos(cct) else CCT_PADRAO
        try:
            base_txt = br(dec(base)) if base not in (None, "") else ""
        except ValueError:
            base_txt = str(base)
        self._itens.append({"codigo": cod, "descricao": desc or catalogo.descricao(cod, self._data()),
                            "cclasstrib": cct, "cct_desc": (self._cct.get(cct) or {}).get("descricao", ""),
                            "base": base_txt, "qtd": "" if qtd is None else str(qtd), "unid": unid or "UN"})

    def preencher_exemplo(self):
        self._itens = []
        for cod, cct, base, qtd, unid, desc in planilhas.EXEMPLO_REGIME:
            self._incluir(cod, cct, base, qtd, unid, "")
        self._atualizar_lista()
