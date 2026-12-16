# Componentes de terceiros

A Calculadora da Reforma distribui, sem alterações no código de cálculo, os seguintes projetos publicados pela Secretaria Especial da Receita Federal do Brasil em parceria com o Serpro (Portaria Cotec nº 342, de 12 de novembro de 2026), sob a licença MIT:

- Calculadora de Tributos — Regime Regular — https://github.com/ReceitaFederal/calculadora-rtc-regime-regular
- Calculadora de Tributos — Simples Nacional — https://github.com/ReceitaFederal/calculadora-rtc-simples-nacional
- DANFSe Service — https://github.com/ReceitaFederal/calculadora-rtc-gerador-danfse (a Calculadora da Reforma acrescenta apenas um ponto de entrada de linha de comando, `cmd/danfse-lote`, que chama o mesmo serviço de geração do PDF)

Os textos das licenças acompanham a instalação em `motores\licencas`. Componentes de terceiros desses projetos seguem suas próprias licenças (art. 5º da portaria).

A publicação desses códigos não implica suporte, manutenção ou validação, pela Receita Federal, de usos externos, nem atribui efeito normativo aos códigos-fonte (art. 6º da portaria). A Calculadora da Reforma não é um produto da Receita Federal nem do Serpro.

Também acompanham o programa: Eclipse Temurin (OpenJDK, GPLv2 com Classpath Exception), Qt for Python/PySide6 (LGPLv3) e openpyxl (MIT).
