# 7. Porta de acesso que entrega uma cópia

**Situação:** aceita em dezembro de 2026

## Contexto

O DuckDB é um arquivo. Quem abre o arquivo vê tudo, porque não existe permissão por tabela nem por coluna. Mesmo assim, quem atende cliente não precisa ver transação, e quem monta relatório não precisa da marca de cada pessoa.

## Opções

1. **Ler a consulta e recusar o que for proibido.** Depende de entender todo o SQL possível. Basta um caso esquecido para vazar.
2. **Trocar para um banco com permissões, como o PostgreSQL.** Resolve de verdade, mas traz um servidor para um projeto que hoje roda de graça e sem manutenção.
3. **Copiar só o permitido para um banco vazio e consultar ali.** O que o perfil não vê não existe na cópia.

## Decisão

A terceira. A leitura da consulta continua existindo, mas só para dar uma mensagem clara e para o registro. Se ela errar, a tabela proibida simplesmente não está lá. Depois da cópia, o acesso a arquivos e à internet é desligado e a configuração é travada.

As marcas de pessoa chegam embaralhadas com um segredo que dura uma consulta. Dá para contar pessoas diferentes, mas não para seguir a mesma pessoa de uma consulta para outra.

## O que isso custa

- Cada consulta copia as tabelas que usa. Com milhões de linhas, isso leva alguns segundos.
- **Vale só para quem entra pela porta.** Quem tem o arquivo do banco na mão continua vendo tudo, então o arquivo precisa ficar só com quem mantém o armazém.
- O perfil é informado na chamada. Num uso com várias pessoas, ele teria que vir do login.
- O registro é encadeado: mudar ou tirar uma linha do meio aparece na conferência. Apagar as últimas linhas não aparece, a menos que a última marca também seja guardada em outro lugar.
