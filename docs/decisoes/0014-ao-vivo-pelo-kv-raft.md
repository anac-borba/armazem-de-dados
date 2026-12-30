# 14. Leitura ao vivo pelo KV Raft

**Situação:** aceita em dezembro de 2026

## Contexto

A carga é diária. Para saber como está a fila de renderização agora, era preciso olhar no próprio Render Farm.

## Opções

1. **Rodar a carga a cada minuto.** Refaria quase tudo para mudar poucas linhas.
2. **Kafka com Flink ou Spark.** É o caminho comum em empresas, e grande demais para isto.
3. **O KV Raft**, que já publica cada escrita confirmada, em ordem, e aceita retomar de um ponto.

## Decisão

A terceira. Um processo pede as mudanças depois da última que leu e fica esperando quando não há nenhuma. As mudanças e a posição de leitura entram na mesma transação. Assim, cair no meio não perde nem repete nada, sem o KV Raft precisar saber quem está lendo.

O contrato é o mesmo da carga diária, e o que não cabe nele vai para uma quarentena separada.

`python3 -m armazem.ao_vivo conferir` compara os dois caminhos. No teste, 5.958 mudanças passaram por um cluster de três nós, com um deles derrubado no meio, e os dois chegaram ao mesmo estado. A 400 mudanças por segundo, 95% apareceram em até 0,6 segundo.

## Consequências

- Se o processo ficar parado tempo demais, o KV Raft já terá descartado o que faltava. Ele parte então de um retrato: o estado final fica certo, mas as mudanças do meio se perdem.
- Fica num arquivo à parte, porque o DuckDB aceita um só processo escrevendo.
- Os dados são do cenário simulado, repetidos por `fontes/tocar.py`.
