"""Exportação e importação de planilhas Excel (.xlsx)."""
import datetime as dt
from decimal import Decimal

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from . import APP_NAME, __version__
from .calculos import dec

ROXO = "6D3CF0"
_CAB = PatternFill("solid", fgColor=ROXO)
_FINO = Side(style="thin", color="E6E3F0")


def _num(v):
    if v in (None, ""):
        return None
    if isinstance(v, (int, float)):
        return v
    try:
        d = dec(v)
        return float(d) if d is not None else v
    except (ValueError, ArithmeticError):
        return v


def exportar(caminho, titulo, colunas, linhas, info=None, totais=None, numericas=(), percentuais=()):
    wb = Workbook()
    ws = wb.active
    ws.title = titulo[:31]
    ws["A1"] = titulo
    ws["A1"].font = Font(bold=True, size=14, color=ROXO)
    lin = 2
    for k, v in (info or {}).items():
        ws.cell(lin, 1, k).font = Font(bold=True)
        ws.cell(lin, 2, v)
        lin += 1
    ws.cell(lin, 1, f"Gerado pela {APP_NAME} {__version__} em {dt.datetime.now():%d/%m/%Y %H:%M} com as "
                    "calculadoras oficiais da Receita Federal").font = Font(italic=True, color="6C6880", size=9)
    lin += 2
    cab = lin
    for c, nome in enumerate(colunas, 1):
        cel = ws.cell(cab, c, nome)
        cel.font = Font(bold=True, color="FFFFFF")
        cel.fill = _CAB
        cel.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    for r, linha in enumerate(linhas, cab + 1):
        for c, v in enumerate(linha, 1):
            k = c - 1
            if k in numericas or k in percentuais:
                v = _num(v)
            cel = ws.cell(r, c, v)
            cel.border = Border(bottom=_FINO)
            if k in numericas:
                cel.number_format = '#,##0.00'
            elif k in percentuais and isinstance(v, (int, float)):
                cel.number_format = '0.00##'
    fim = cab + len(linhas)
    if totais:
        fim += 2
        ws.cell(fim, 1, "Totais").font = Font(bold=True, color=ROXO, size=12)
        for k, v in totais.items():
            fim += 1
            ws.cell(fim, 1, k).font = Font(bold=True)
            cel = ws.cell(fim, 2, _num(v))
            cel.number_format = '#,##0.00'
    for c, nome in enumerate(colunas, 1):
        larg = max([len(str(nome))] + [len(str(l[c - 1] or "")) for l in linhas[:500]]) + 2
        ws.column_dimensions[get_column_letter(c)].width = min(max(larg, 9), 60)
    ws.freeze_panes = ws.cell(cab + 1, 1)
    wb.save(caminho)


# ------------------------------------------------------------------ modelos de importação
MODELO_REGIME = ["NCM ou NBS", "cClassTrib", "Base de cálculo (R$)", "Quantidade", "Unidade", "Descrição (opcional)"]
EXEMPLO_REGIME = [["84713012", "000001", 1500.00, 1, "UN", "Notebook"],
                  ["10063021", "200003", 100.00, 20, "KG", "Arroz (cesta básica)"],
                  ["122011200", "200028", 1200.00, None, None, "Serviço de educação"]]
MODELO_SIMPLES = ["Atividade (cAtivSN)", "cClassTrib", "NCM ou NBS", "Receita / base (R$)", "IS (R$)",
                  "CBS efetiva %", "IBS efetiva %", "Descrição (opcional)"]
EXEMPLO_SIMPLES = [["01", "000001", "84713012", 1000.00, 0, 2.75, 0.05, "Revenda de mercadoria"]]


def salvar_modelo(caminho, colunas, exemplo, titulo):
    wb = Workbook()
    ws = wb.active
    ws.title = "Itens"
    for c, nome in enumerate(colunas, 1):
        cel = ws.cell(1, c, nome)
        cel.font = Font(bold=True, color="FFFFFF")
        cel.fill = _CAB
        ws.column_dimensions[get_column_letter(c)].width = max(len(nome) + 4, 14)
    for r, linha in enumerate(exemplo, 2):
        for c, v in enumerate(linha, 1):
            cel = ws.cell(r, c, v)
            if c <= 3 and isinstance(v, str):
                cel.number_format = "@"
    ws2 = wb.create_sheet("Instruções")
    ws2["A1"] = titulo
    ws2["A1"].font = Font(bold=True, size=13, color=ROXO)
    ws2["A3"] = "Preencha uma linha por item na aba Itens, a partir da linha 2 (apague os exemplos)."
    ws2["A4"] = "Códigos (NCM, NBS, cClassTrib, atividade) podem ter pontos ou não; formate a coluna como Texto."
    ws2["A5"] = "Valores podem usar vírgula ou ponto decimal."
    wb.save(caminho)


def ler_itens(caminho, n_colunas):
    """Lê a primeira aba a partir da linha 2. Devolve lista de listas de texto (n_colunas cada)."""
    wb = load_workbook(caminho, data_only=True, read_only=True)
    ws = wb.worksheets[0]
    itens = []
    for i, row in enumerate(ws.iter_rows(values_only=True)):
        if i == 0:
            continue
        vals = list(row[:n_colunas]) + [None] * max(0, n_colunas - len(row))
        if all(v in (None, "") for v in vals[:4]):
            continue
        out = []
        for v in vals:
            if v is None:
                out.append("")
            elif isinstance(v, float) and v.is_integer() and abs(v) < 1e15:
                out.append(str(int(v)) if False else _fmt_float(v))
            elif isinstance(v, (int, float, Decimal)):
                out.append(_fmt_float(v))
            else:
                out.append(str(v).strip())
        itens.append(out)
    wb.close()
    return itens


def _fmt_float(v):
    d = Decimal(str(v))
    s = format(d.normalize(), "f") if d == d.to_integral() else format(d, "f")
    return s.replace(".", ",")
