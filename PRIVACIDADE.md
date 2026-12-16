# Privacidade

A Calculadora da Reforma roda inteiramente no computador de quem o usa.

- Os itens, valores, planilhas e XMLs de NFS-e são processados localmente pelas calculadoras da Receita Federal que vêm junto com o programa. Nada é enviado para a internet.
- As calculadoras escutam apenas no endereço interno `127.0.0.1` (não ficam acessíveis pela rede).
- A única conexão externa é a verificação de nova versão, que consulta a página de versões do projeto no GitHub (https://github.com/lohanlilson/calculadora-da-reforma/releases) sem enviar nenhum dado do usuário.
- Registros técnicos (logs) das calculadoras ficam em `%LOCALAPPDATA%\Calculadora da Reforma\logs` e podem ser apagados a qualquer momento.

Dúvidas: lohanlilson@gmail.com
