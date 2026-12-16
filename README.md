# Calculadora da Reforma

Assistente da Reforma Tributária do Consumo (CBS, IBS e Imposto Seletivo — LC 214/2025) para escritórios de contabilidade, para Windows. Usa as **calculadoras de código aberto publicadas pela Receita Federal** (Portaria Cotec nº 342/2026), rodando no próprio computador, sem internet e sem enviar dados a ninguém.

- **Regime regular** — simula CBS, IBS estadual, IBS municipal e IS item a item (NCM/NBS, cClassTrib, base), com a memória de cálculo oficial, situação de cada item (calculado, simulado, erro) e totais
- **Simples Nacional** — CBS e IBS de optantes (NF-e/NFC-e, CRT 1 e 2), por atividade do Simples e alíquotas efetivas do período
- **Tabelas oficiais** — classificações tributárias (cClassTrib) com reduções e fundamentação legal, NCM, NBS, atividades do Simples, alíquotas de referência de 2026 e conferência de NCM/NBS × cClassTrib, por data de vigência
- **DANFSe em lote** — PDF do DANFSe de uma pasta inteira de XMLs de NFS-e (padrão nacional)
- Importa itens de planilha Excel (com modelo pronto) e exporta todos os resultados para Excel

## Download

[Calculadora-da-Reforma-Setup.exe](https://github.com/lohanlilson/calculadora-da-reforma/releases/latest/download/Calculadora-da-Reforma-Setup.exe) — Windows 10 ou 11, 64 bits.

## Como funciona

O instalador traz as três peças oficiais da Receita/Serpro já compiladas e um Java mínimo próprio:

| Peça | Projeto da Receita Federal | Uso na Calculadora da Reforma |
|---|---|---|
| `regime.jar` | [calculadora-rtc-regime-regular](https://github.com/ReceitaFederal/calculadora-rtc-regime-regular) | cálculo do regime regular e dados abertos |
| `simples.jar` | [calculadora-rtc-simples-nacional](https://github.com/ReceitaFederal/calculadora-rtc-simples-nacional) | cálculo do Simples Nacional |
| `danfse-lote.exe` | [calculadora-rtc-gerador-danfse](https://github.com/ReceitaFederal/calculadora-rtc-gerador-danfse) | DANFSe em PDF (mesmo código, chamado por linha de comando) |
| `calculadora-pro.db` | scripts Flyway do regime regular | tabelas oficiais (cClassTrib, NCM, NBS, alíquotas…) |

As calculadoras sobem em segundo plano só em `127.0.0.1`, em portas livres, e fecham junto com a Calculadora da Reforma. Os commits usados ficam fixados em `motores.lock.json` (lista completa em `motores\VERSOES.txt` na pasta instalada).

Os resultados são simulações de apoio: não substituem a análise do contador e, como diz a própria portaria, os códigos da Receita não têm efeito normativo.

## Desenvolvimento

Requisitos: Python 3.12, JDK 25, Go 1.27, Git e (para o instalador) Inno Setup 6.

```
pip install -r requirements.txt
python tools/montar_motores.py           # compila os motores da Receita em motores/
python main.py
python main.py --selftest saida.txt      # autoteste completo
python build.py                          # executável + instalador
python tools/montar_motores.py --ultima  # atualiza para a última versão das calculadoras
```

### Publicar uma melhoria

1. Aumente `__version__` em `reforma/__init__.py` (ex.: 1.0.1 → 1.0.2) e descreva a novidade no topo do `CHANGELOG.md`
2. Envie para a branch `main`

O GitHub Actions compila as calculadoras da Receita, gera o instalador, testa o executável, simula a atualização a partir da versão publicada (com o programa aberto) e publica a Release. Quem já tem o programa recebe o aviso ao abrir, com as novidades do `CHANGELOG.md`, e atualiza com um clique: o programa baixa, confere o SHA-256, instala em silêncio e reabre na versão nova.

© 2026 Lohan Lilson S. Lopes — lohanlilson@gmail.com · Licença MIT (veja `AVISOS.md` para os componentes de terceiros)
