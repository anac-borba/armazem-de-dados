# 15. Kafka entre o KV Raft e o armazém

**Situação:** aceita em dezembro de 2026, como caminho opcional

## Contexto

A leitura ao vivo ([decisão 14](0014-ao-vivo-pelo-kv-raft.md)) pede as mudanças direto ao KV Raft. Se quem lê ficar parado tempo demais, o KV Raft já descartou o que faltava, e as mudanças do meio se perdem. Além disso, cada leitor novo pesa no banco.

## Opções

1. **Aumentar o histórico do KV Raft.** O log de um banco não é lugar para guardar uma semana de mudanças.
2. **Kafka Connect com Debezium.** É o caminho comum, mas não existe conector para o KV Raft.
3. **Uma ponte pequena**, que lê as mudanças e publica no Kafka.

## Decisão

A terceira. A ponte publica as mudanças e a posição de leitura na mesma transação do Kafka. Do outro lado, o armazém guarda as linhas e a posição do Kafka na mesma transação do DuckDB. Assim, os dois podem cair em qualquer momento sem perder nem repetir.

A chave de cada mensagem é a tarefa. As mudanças de uma tarefa caem sempre na mesma partição e chegam em ordem.

O teste derruba a ponte e o leitor no meio de 5.958 mudanças, liga os dois de novo e compara com a carga diária. O estado final é o mesmo, e as 5.958 estão lá, uma vez cada.

## Consequências

- O Kafka guarda sete dias, então o armazém pode parar por dias e continuar de onde estava.
- É mais uma peça para manter. Para o tamanho deste projeto, a leitura direta basta, e ela continua sendo o padrão.
- Só o KV Raft que publica precisa estar no ar para a ponte funcionar. O armazém nunca fala com ele.
