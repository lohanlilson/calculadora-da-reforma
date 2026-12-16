"""Autoteste: sobe os motores, calcula, consulta tabelas, gera um DANFSe e abre a janela (sem mostrar).

Uso: CalculadoraDaReforma.exe --selftest saida.txt   (código de saída 0 = tudo certo)
"""
import datetime as dt
import os
import sys
import tempfile
import time
import traceback
from decimal import Decimal

NFSE_EXEMPLO = """<NFSe versao="1.00">
<infNFSe Id="NFS123" dhProc="2026-07-14T10:00:00-03:00">
<nNFSe>1</nNFSe><ambGer>1</ambGer><cStat>100</cStat>
<DPS><infDPS><nDPS>1</nDPS><serie>1</serie><dhEmi>2026-07-14T10:00:00-03:00</dhEmi><dCompet>2026-07-14</dCompet>
<tpEmit>1</tpEmit><tpAmb>1</tpAmb><prest><regTrib><opSimpNac>1</opSimpNac></regTrib></prest>
<serv><cServ><cTribNac>010101</cTribNac><xDescServ>Servico de Teste Calculadora da Reforma</xDescServ></cServ>
<infoCompl><xInfComp>Autoteste</xInfComp></infoCompl></serv>
<valores><vServPrest><vServ>100</vServ></vServPrest><trib><tribMun><tribISSQN>1</tribISSQN></tribMun></trib></valores>
</infDPS></DPS>
<emit><CNPJ>12345678000195</CNPJ><xNome>Prestador Teste</xNome><enderNac><cMun>5208707</cMun><CEP>74000000</CEP></enderNac></emit>
<valores><vLiq>100</vLiq></valores>
</infNFSe></NFSe>"""


def executar(saida):
    linhas = []
    falhas = 0

    def log(msg):
        linhas.append(msg)
        print(msg, flush=True)

    def checar(nome, fn):
        nonlocal falhas
        t = time.time()
        try:
            r = fn()
            log(f"[OK]  {nome} ({time.time() - t:.1f}s){' — ' + str(r) if r else ''}")
        except Exception as e:  # noqa: BLE001
            falhas += 1
            log(f"[ERRO] {nome}: {e}")
            linhas.append(traceback.format_exc())

    from . import __version__, calculos, dados, motores, pasta_motores, planilhas
    log(f"Calculadora da Reforma {__version__} — autoteste {dt.datetime.now():%d/%m/%Y %H:%M:%S}")
    log(f"Motores em: {pasta_motores()}")
    log(f"Java: {motores.achar_java()}  ·  DANFSe: {motores.achar_danfse()}")

    motores.regime.iniciar()
    motores.simples.iniciar()
    checar("Motor regime regular inicia", lambda: (motores.regime.aguardar(240), f"porta {motores.regime.porta}")[1])
    checar("Motor Simples Nacional inicia", lambda: (motores.simples.aguardar(240), f"porta {motores.simples.porta}")[1])

    def calc_2026():
        req = calculos.requisicao_regime(dt.date(2026, 8, 10), "GO", 5208707,
                                         [{"codigo": "84713012", "cclasstrib": "000001", "base": "1.000,00"}])
        r = motores.regime.post("/calculadora/observabilidade/regime-geral", req)
        linhas_, _, tot = calculos.linhas_regime(r, [{"codigo": "84713012", "cclasstrib": "000001"}])
        assert linhas_[0][1] == "Calculado", linhas_[0]
        assert Decimal(tot["CBS"]) == Decimal("9.00"), tot
        return f"CBS {tot['CBS']} · IBS {tot['IBS']}"
    checar("Cálculo regime regular 2026 (alíquotas de referência)", calc_2026)

    def calc_2027():
        itens = [{"codigo": c, "cclasstrib": t, "base": b} for c, t, b in
                 (("10063021", "200003", "100"), ("122011200", "200028", "1200"))]
        req = calculos.requisicao_regime(dt.date(2027, 3, 10), "GO", 5208707, itens, calculos.aliquotas_sugeridas(2027))
        r = motores.regime.post("/calculadora/observabilidade/regime-geral", req)
        l, _, tot = calculos.linhas_regime(r, itens)
        assert all(x[1] == "Simulado" for x in l), l
        assert Decimal(tot["CBS"]) == Decimal("42.24"), tot
        return f"CBS {tot['CBS']} · IBS {tot['IBS']}"
    checar("Cálculo regime regular 2027 (redução 100% e 60%)", calc_2027)

    def calc_simples():
        itens = [{"atividade": "01", "cclasstrib": "000001", "codigo": "84713012", "base": "1000", "vis": "0",
                  "pcbs": "2,75", "pibs": "0,05"}]
        req = calculos.requisicao_simples(dt.date(2027, 3, 15), "55", "1", itens)
        r = motores.simples.post("/calculadora/observabilidade/simples-nacional", req)
        l, _, tot = calculos.linhas_simples(r, itens)
        assert l[0][1] == "Calculado", l
        assert Decimal(tot["Total"]) == Decimal("28.00"), tot
        return f"total {tot['Total']}"
    checar("Cálculo Simples Nacional", calc_simples)

    checar("Tabela cClassTrib", lambda: f"{len(dados.classificacoes(dt.date(2027, 1, 1)))} classificações")
    checar("Tabela NCM", lambda: f"{len(dados.ncms(dt.date(2027, 1, 1)))} NCMs")
    checar("Municípios de GO", lambda: f"{len(dados.municipios('GO'))} municípios")
    checar("Atividades do Simples", lambda: f"{len(dados.atividades_simples(dt.date(2027, 1, 1)))} atividades")

    def danfse():
        pasta = tempfile.mkdtemp(prefix="reforma-")
        xml = os.path.join(pasta, "nota.xml")
        pdf = os.path.join(pasta, "nota.pdf")
        open(xml, "w", encoding="utf-8").write(NFSE_EXEMPLO)
        res = motores.gerar_danfse([(xml, pdf)], stc=0, canhoto=True)
        assert res and res[0]["ok"], res
        assert open(pdf, "rb").read(5) == b"%PDF-"
        return f"{os.path.getsize(pdf)} bytes"
    checar("DANFSe em PDF", danfse)

    def excel():
        pasta = tempfile.mkdtemp(prefix="reforma-")
        c = os.path.join(pasta, "t.xlsx")
        planilhas.salvar_modelo(c, planilhas.MODELO_REGIME, planilhas.EXEMPLO_REGIME, "t")
        itens = planilhas.ler_itens(c, 6)
        assert len(itens) == 3 and itens[0][0] == "84713012", itens
        planilhas.exportar(os.path.join(pasta, "r.xlsx"), "teste", ["a", "b"], [[1, "2,5"]], {"x": "y"}, {"T": "1"},
                           (1,))
        return "modelo, importação e exportação"
    checar("Planilhas Excel", excel)

    def atualizacao():
        from . import atualizador
        assert atualizador.versao_tupla("1.10.0") > atualizador.versao_tupla("1.9.3")
        try:
            info = atualizador.consultar()
        except Exception as e:  # noqa: BLE001  (sem internet não é falha do programa)
            return f"sem conexão: {e}"
        assert info["versao"], info
        return f"última publicada {info['versao']} (sha256 {'ok' if info['sha256'] else 'ausente'})"
    checar("Consulta de atualização", atualizacao)

    def janela():
        from PySide6.QtWidgets import QApplication
        from . import tema
        app = QApplication.instance() or QApplication(sys.argv)
        tema.aplicar(app, False)
        from .janela import Janela
        j = Janela()
        for i in range(j.abas.count()):
            j.abas.setCurrentIndex(i)
            app.processEvents()
        j.regime.preencher_exemplo()
        j.simples.preencher_exemplo()
        app.processEvents()
        assert len(j.regime.ler_itens()) == 3
        j.close()
        return f"{j.abas.count()} abas"
    checar("Janela principal", janela)

    motores.parar_todos()
    log("RESULTADO: " + ("TUDO CERTO" if not falhas else f"{falhas} FALHA(S)"))
    if saida:
        with open(saida, "w", encoding="utf-8") as f:
            f.write("\n".join(linhas) + "\n")
    return 0 if not falhas else 1
