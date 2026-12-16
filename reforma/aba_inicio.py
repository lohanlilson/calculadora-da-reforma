"""Tela de início: o que dá para fazer, em linguagem simples."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QGridLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from .comum import rolavel, rotulo

OPCOES = [
    ("Calcular CBS e IBS — empresa do regime normal",
     "Para clientes do Lucro Real ou Presumido. Escolha os produtos ou serviços pelo nome, informe os valores e "
     "veja quanto de CBS e IBS incide em cada item, com a explicação oficial do cálculo.", 1),
    ("Calcular CBS e IBS — empresa do Simples Nacional",
     "Para clientes do Simples (a partir de 2027). Informe a atividade, os valores e as alíquotas efetivas do "
     "cliente no mês.", 2),
    ("Consultar tabelas oficiais",
     "Classificações tributárias (com reduções e base legal), NCM, NBS, atividades do Simples e alíquotas. "
     "Também confere se um NCM pode usar uma classificação.", 3),
    ("Gerar PDF de notas de serviço (DANFSe)",
     "Escolha uma pasta com os XMLs das NFS-e e o programa gera o PDF de cada nota de uma vez.", 4),
]


class _Opcao(QFrame):
    clicado = Signal(int)

    def __init__(self, titulo, texto, destino):
        super().__init__()
        self.setObjectName("Opcao")
        self.setCursor(Qt.PointingHandCursor)
        self.destino = destino
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(8)
        lay.addWidget(rotulo(titulo, "OpcaoTitulo", True))
        lay.addWidget(rotulo(texto, None, True))
        lay.addStretch(1)
        b = QPushButton("Abrir  →")
        b.setObjectName("Primary")
        b.clicked.connect(lambda: self.clicado.emit(self.destino))
        lay.addWidget(b, 0, Qt.AlignLeft)
        self.setMinimumHeight(170)

    def mouseReleaseEvent(self, e):
        self.clicado.emit(self.destino)
        super().mouseReleaseEvent(e)


class AbaInicio(QWidget):
    ir_para = Signal(int)
    status = Signal(str)

    def __init__(self):
        super().__init__()
        miolo = QWidget()
        raiz = QVBoxLayout(miolo)
        raiz.setContentsMargins(24, 18, 24, 18)
        raiz.setSpacing(14)
        t = rotulo("O que você quer fazer?", "PassoTitulo")
        t.setStyleSheet("font-size: 20px;")
        raiz.addWidget(t)
        self.aviso = rotulo("", "Dica", True)
        raiz.addWidget(self.aviso)
        g = QGridLayout()
        g.setSpacing(14)
        for i, (tit, txt, dest) in enumerate(OPCOES):
            o = _Opcao(tit, txt, dest)
            o.clicado.connect(self.ir_para.emit)
            g.addWidget(o, i // 2, i % 2)
        raiz.addLayout(g)
        raiz.addWidget(rotulo(
            "Tudo roda no seu computador, com as calculadoras de código aberto publicadas pela Receita Federal. "
            "Nenhum dado de cliente sai daqui. Os resultados são simulações de apoio e não substituem a análise "
            "do contador.", "Dica", True))
        raiz.addStretch(1)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(rolavel(miolo))
        self.definir_estado("iniciando")

    def definir_estado(self, estado, erro=""):
        txt = {"iniciando": "⏳ Preparando as calculadoras da Receita… leva uns 15 segundos na primeira abertura. "
                            "Você já pode escolher uma opção.",
               "pronto": "✅ Calculadoras prontas.",
               "erro": f"⚠️ Não foi possível iniciar as calculadoras: {erro} — use Ajuda → Reiniciar calculadoras.",
               "parado": ""}.get(estado, "")
        self.aviso.setText(txt)
