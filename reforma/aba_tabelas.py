"""Aba "Tabelas oficiais": cClassTrib, fundamentação legal, NCM, NBS, atividades do Simples e alíquotas."""
import html
import re

from PySide6.QtCore import QDate, Qt, Signal
from PySide6.QtWidgets import (QDateEdit, QHBoxLayout, QLineEdit, QListWidget, QPushButton, QSplitter,
                               QStackedWidget, QTextBrowser, QVBoxLayout, QWidget)

from . import dados, motores, planilhas
from .calculos import br, so_digitos, tipo_codigo
from .comum import TabelaConsulta, abrir_arquivo, aviso, card, em_segundo_plano, escolher_salvar, rotulo

SECOES = ["Classificações tributárias (cClassTrib)", "Fundamentação legal", "NCM", "NBS",
          "Atividades do Simples Nacional", "Alíquotas de referência (2026)", "Conferir código × cClassTrib"]


def _sim(v):
    return "Sim" if v is True else ("Não" if v is False else ("" if v is None else str(v)))


def _limpa(t):
    return re.sub(r"<[^>]+>", "", str(t or "")).replace("\\n", "\n")


def fmt_ncm(c):
    c = so_digitos(c)
    return f"{c[:4]}.{c[4:6]}.{c[6:]}" if len(c) == 8 else c


def fmt_nbs(c):
    c = so_digitos(c)
    return f"{c[0]}.{c[1:5]}.{c[5:7]}.{c[7:]}" if len(c) == 9 else c


class AbaTabelas(QWidget):
    status = Signal(str)

    def __init__(self):
        super().__init__()
        self._fund = {}
        raiz = QHBoxLayout(self)
        raiz.setContentsMargins(14, 14, 14, 14)
        raiz.setSpacing(12)
        self.lista = QListWidget()
        self.lista.addItems(SECOES)
        self.lista.setFixedWidth(270)
        raiz.addWidget(self.lista)

        direita = QVBoxLayout()
        topo = QHBoxLayout()
        self.titulo = rotulo("", None)
        self.titulo.setStyleSheet("font-size: 16px; font-weight: 700;")
        topo.addWidget(self.titulo)
        topo.addStretch(1)
        topo.addWidget(rotulo("Vigente em", "Muted"))
        self.data = QDateEdit(QDate.currentDate())
        self.data.setCalendarPopup(True)
        self.data.setDisplayFormat("dd/MM/yyyy")
        topo.addWidget(self.data)
        self.b_exp = QPushButton("Exportar Excel…")
        topo.addWidget(self.b_exp)
        direita.addLayout(topo)

        self.pilha = QStackedWidget()
        # página de tabela + detalhe
        pg = QWidget()
        lp = QVBoxLayout(pg)
        lp.setContentsMargins(0, 0, 0, 0)
        sp = QSplitter(Qt.Vertical)
        c1 = card()
        l1 = QVBoxLayout(c1)
        l1.setContentsMargins(10, 10, 10, 10)
        self.tabela = TabelaConsulta()
        l1.addWidget(self.tabela)
        sp.addWidget(c1)
        self.detalhe = QTextBrowser()
        self.detalhe.setOpenExternalLinks(True)
        self.detalhe.setPlaceholderText("Selecione uma linha para ver os detalhes.")
        sp.addWidget(self.detalhe)
        sp.setSizes([480, 220])
        lp.addWidget(sp)
        self.pilha.addWidget(pg)

        # página do conferidor
        pc = card()
        lc = QVBoxLayout(pc)
        lc.setContentsMargins(16, 16, 16, 16)
        lc.addWidget(rotulo("Confira se um NCM (8 dígitos) ou NBS (9 dígitos) pode ser usado com uma "
                            "classificação tributária na data escolhida.", "Muted", True))
        linha = QHBoxLayout()
        self.conf_cod = QLineEdit()
        self.conf_cod.setPlaceholderText("NCM ou NBS")
        self.conf_cct = QLineEdit()
        self.conf_cct.setPlaceholderText("cClassTrib")
        self.b_conf = QPushButton("Conferir")
        self.b_conf.setObjectName("Primary")
        linha.addWidget(self.conf_cod)
        linha.addWidget(self.conf_cct)
        linha.addWidget(self.b_conf)
        lc.addLayout(linha)
        self.conf_res = QTextBrowser()
        lc.addWidget(self.conf_res, 1)
        self.pilha.addWidget(pc)
        direita.addWidget(self.pilha, 1)
        raiz.addLayout(direita, 1)

        self.lista.currentRowChanged.connect(self._secao)
        self.data.dateChanged.connect(lambda _: self._secao(self.lista.currentRow()))
        self.tabela.selecionou.connect(self._detalhar)
        self.b_exp.clicked.connect(self._exportar)
        self.b_conf.clicked.connect(self._conferir)
        self.conf_cct.returnPressed.connect(self._conferir)
        self._secao_atual = -1
        self.lista.setCurrentRow(0)

    def _d(self):
        return self.data.date().toPython()

    def motor_pronto(self):
        self._secao(self.lista.currentRow())

    # ------------------------------------------------------------ seções
    def _secao(self, i):
        self._secao_atual = i
        self.titulo.setText(SECOES[i] if 0 <= i < len(SECOES) else "")
        self.detalhe.clear()
        conf = i == 6
        self.pilha.setCurrentIndex(1 if conf else 0)
        self.b_exp.setEnabled(not conf)
        if conf:
            return
        precisa = motores.simples if i == 4 else motores.regime
        if precisa.estado != "pronto":
            if i == 4:
                precisa.iniciar()
            self.tabela.carregar(["Aguardando o motor iniciar…"], [], [])
            return
        self.tabela.carregar(["Carregando…"], [], [])
        d = self._d()
        fn = {0: lambda: (dados.classificacoes(d), dados.fundamentacoes(d)), 1: lambda: dados.fundamentacoes(d),
              2: lambda: dados.ncms(d), 3: lambda: dados.nbss(d), 4: lambda: dados.atividades_simples(d),
              5: lambda: dados.aliquotas_referencia(d)}[i]
        em_segundo_plano(fn, ao_terminar=lambda r, i=i: self._mostrar(i, r), ao_falhar=self._falhou)

    def _falhou(self, msg):
        self.tabela.carregar(["Sem dados"], [], [])
        self.detalhe.setPlainText(msg)

    def _mostrar(self, i, r):
        if i != self._secao_atual:
            return
        if i == 0:
            ccts, fund = r
            self._fund = {f.get("codigoClassificacaoTributaria"): f for f in fund}
            self.tabela.carregar(
                ["cClassTrib", "CST", "Descrição", "Tratamento", "Tipo de alíquota", "Red. CBS %", "Red. IBS UF %",
                 "Red. IBS Mun %", "Nomenclatura", "Crédito na operação anterior"],
                ccts, ["codigo", lambda x: x["codigo"][:3], "descricao", "descricaoTratamentoTributario",
                       "tipoAliquota", lambda x: br(x.get("percentualReducaoCbs")),
                       lambda x: br(x.get("percentualReducaoIbsUf")), lambda x: br(x.get("percentualReducaoIbsMun")),
                       "nomenclatura", "creditoOperacaoAntecedente"])
        elif i == 1:
            self.tabela.carregar(["cClassTrib", "CST", "Tributos", "Classificação", "Tratamento", "Referência"],
                                 r, ["codigoClassificacaoTributaria", "codigoSituacaoTributaria", "conjuntoTributo",
                                     "descricaoClassificacaoTributaria", "descricaoSituacaoTributaria",
                                     lambda x: _limpa(x.get("referenciaNormativa")).replace("\n", " ")[:160]])
        elif i == 2:
            self.tabela.carregar(["NCM", "Descrição"], r, [lambda x: fmt_ncm(x["ncm"]),
                                                          lambda x: _limpa(x.get("descricao"))])
        elif i == 3:
            self.tabela.carregar(["NBS", "Descrição"], r, [lambda x: fmt_nbs(x["codigo"]), "descricao"])
        elif i == 4:
            self.tabela.carregar(["Código", "Atividade", "Anexo", "Fator R", "Documentos"], r,
                                 ["codigo", "descricao", "rotuloAnexo", lambda x: _sim(x.get("sujeitaFatorR")),
                                  lambda x: ", ".join(x.get("tpDocsAdmissiveis") or []) or "Todos"])
        elif i == 5:
            if not r:
                self.tabela.carregar(["Sem alíquotas de referência nesta data"], [], [])
                self.detalhe.setHtml("As alíquotas de referência estão cadastradas apenas para <b>2026</b> (ano de "
                                     "teste). A partir de 2027 as alíquotas nominais devem ser informadas na "
                                     "simulação. Mude a data para 2026 para ver a tabela.")
                return
            self.tabela.carregar(["Ente", "Código IBGE", "Alíquota de referência %"], r,
                                 ["ente", "codigo", lambda x: br(x.get("aliquota"), 2) if x.get("aliquota")
                                  is not None else "—"])
        self.status.emit(f"{SECOES[i]}: {len(r[0] if i == 0 else r)} registros.")

    # ------------------------------------------------------------ detalhes
    def _detalhar(self, reg):
        i = self._secao_atual
        e = html.escape
        if i == 0:
            linhas = [("Código", reg.get("codigo")), ("CST", reg.get("codigo", "")[:3]),
                      ("Descrição", reg.get("descricao")), ("Tratamento", reg.get("descricaoTratamentoTributario")),
                      ("Tipo de alíquota", reg.get("tipoAliquota")),
                      ("Redução CBS / IBS UF / IBS Mun", f"{br(reg.get('percentualReducaoCbs'))}% / "
                       f"{br(reg.get('percentualReducaoIbsUf'))}% / {br(reg.get('percentualReducaoIbsMun'))}%"),
                      ("Nomenclatura", reg.get("nomenclatura")),
                      ("Crédito da operação anterior", reg.get("creditoOperacaoAntecedente")),
                      ("Adquirente apropria crédito CBS / IBS",
                       f"{_sim(reg.get('indicaApropriacaoCreditoAdquirenteCbs'))} / "
                       f"{_sim(reg.get('indicaApropriacaoCreditoAdquirenteIbs'))}"),
                      ("Crédito presumido (fornecedor / adquirente)",
                       f"{_sim(reg.get('indicaCreditoPresumidoFornecedor'))} / "
                       f"{_sim(reg.get('indicaCreditoPresumidoAdquirente'))}"),
                      ("Documentos", ", ".join(t.get("sigla", "") for t in reg.get("tiposDfeClassificacao") or [])),
                      ("Atualizado em", reg.get("dataAtualizacao"))]
            corpo = "".join(f"<tr><td style='color:gray;padding-right:14px'>{e(str(a))}</td><td>{e(str(b or ''))}"
                            f"</td></tr>" for a, b in linhas)
            f = self._fund.get(reg.get("codigo"))
            extra = ""
            if f:
                extra = (f"<h4>Fundamentação legal</h4><p><b>{e(_limpa(f.get('referenciaNormativa')))}</b></p>"
                         f"<p style='white-space:pre-wrap'>{e(_limpa(f.get('texto')))}</p>")
            self.detalhe.setHtml(f"<table>{corpo}</table>{extra}")
        elif i == 1:
            self.detalhe.setHtml(f"<h4>{e(reg.get('codigoClassificacaoTributaria', ''))} — "
                                 f"{e(reg.get('descricaoClassificacaoTributaria', ''))}</h4>"
                                 f"<p><b>{e(_limpa(reg.get('referenciaNormativa')))}</b></p>"
                                 f"<p style='white-space:pre-wrap'>{e(_limpa(reg.get('texto')))}</p>")
        elif i in (2, 3):
            cod = so_digitos(reg.get("ncm") or reg.get("codigo"))
            fn = dados.ncm_detalhe if i == 2 else dados.nbs_detalhe
            em_segundo_plano(fn, cod, self._d(), ao_terminar=lambda d, cod=cod, i=i: self._hierarquia(cod, i, d),
                             ao_falhar=lambda m: self.detalhe.setPlainText(m))
        elif i == 4:
            self.detalhe.setHtml(
                f"<h4>Atividade {e(reg.get('codigo', ''))}</h4><p>{e(reg.get('descricao', ''))}</p>"
                f"<p>Anexo: <b>{e(str(reg.get('rotuloAnexo') or ''))}</b> · Sujeita ao fator R: "
                f"{_sim(reg.get('sujeitaFatorR'))}"
                + (f" (com fator R ≥ 28%: Anexo {e(str(reg.get('anexoComFatorR')))})" if reg.get('anexoComFatorR')
                   else "") + "</p>")

    def _hierarquia(self, cod, i, d):
        e = html.escape
        rot = [("capitulo", "Capítulo"), ("posicao", "Posição"), ("subposicao", "Subposição"), ("item", "Item"),
               ("subitem", "Subitem")]
        partes = [f"<h4>{'NCM ' + fmt_ncm(cod) if i == 2 else 'NBS ' + fmt_nbs(cod)}</h4><table>"]
        for k, r in rot:
            if d.get(k):
                partes.append(f"<tr><td style='color:gray;padding-right:14px'>{r}</td><td>{e(_limpa(d[k]))}</td></tr>")
        partes.append(f"<tr><td style='color:gray;padding-right:14px'>Imposto Seletivo</td>"
                      f"<td>{_sim(d.get('tributadoPeloImpostoSeletivo'))}</td></tr></table>")
        self.detalhe.setHtml("".join(partes))

    # ------------------------------------------------------------ conferidor
    def _conferir(self):
        cod, cct = so_digitos(self.conf_cod.text()), so_digitos(self.conf_cct.text()).zfill(6)
        tc = tipo_codigo(cod)
        if not tc or len(cct) != 6:
            return aviso(self, "Conferir", "Informe um NCM (8 dígitos) ou NBS (9 dígitos) e um cClassTrib (6 dígitos).")
        fn = dados.ncm_aplicavel if tc == "ncm" else dados.nbs_aplicavel

        def ok(r):
            v = r.get("valido")
            cor = "#1f9d55" if v else "#e5484d"
            txt = "pode ser usado" if v else "NÃO pode ser usado"
            self.conf_res.setHtml(f"<p style='font-size:15px'><b style='color:{cor}'>{tc.upper()} "
                                  f"{fmt_ncm(cod) if tc == 'ncm' else fmt_nbs(cod)} {txt}</b> com a classificação "
                                  f"<b>{cct}</b> em {self._d():%d/%m/%Y}.</p>")

        em_segundo_plano(fn, cct, cod, self._d(), ao_terminar=ok,
                         ao_falhar=lambda m: self.conf_res.setHtml(f"<p style='color:#e5484d'>{html.escape(m)}</p>"))

    # ------------------------------------------------------------ exportar
    def _exportar(self):
        cols, linhas = self.tabela.linhas_visiveis()
        if not linhas:
            return aviso(self, "Exportar", "Não há linhas para exportar.")
        nome = SECOES[self._secao_atual].split(" (")[0]
        caminho = escolher_salvar(self, "Exportar tabela", f"{nome} {self._d():%Y-%m-%d}.xlsx")
        if not caminho:
            return
        try:
            planilhas.exportar(caminho, nome, cols, linhas,
                               {"Vigência": self._d().strftime("%d/%m/%Y"),
                                "Filtro": self.tabela.busca.text() or "(nenhum)"})
        except PermissionError:
            return aviso(self, "Exportar", "Feche a planilha no Excel e tente de novo.")
        abrir_arquivo(caminho)
