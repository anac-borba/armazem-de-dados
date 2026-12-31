# Desempenho

Medido no computador do GitHub Actions, com 4 núcleos, e no DuckDB 2.0.1. Os dados são os erros do cenário, repetidos em dois anos de datas. Para repetir: `python -m desempenho.medir 1,10,50`.

## O que a organização dos arquivos economiza

A pergunta é "quais partes do site deram mais erro numa semana de março, neste site?", sobre 20 milhões de linhas. As três formas dão a mesma resposta.

| Como os dados estão guardados | Tempo | Blocos abertos |
| --- | --- | --- |
| Um arquivo, na ordem de chegada | 190 a 344 ms | 163 |
| Um arquivo, ordenado por dia e site | 14 a 26 ms | 2 |
| Uma pasta por mês, ordenada por site | 16 a 18 ms | 2 |

O arquivo é dividido em blocos, e cada um anota o menor e o maior valor de cada coluna. Com os dias espalhados, todo bloco pode ter a semana procurada, então todos são lidos. Com os dias em ordem, o banco descarta quase tudo sem abrir.

Separar em pastas por mês não ganhou nada além disso. Neste tamanho, ordenar basta.

## Quando o Spark compensa

A mesma transformação, com duas junções, contagem de pessoas diferentes e um acumulado por mês, rodou nos dois. Os resultados são iguais.

| Linhas | DuckDB | Spark | Diferença |
| --- | --- | --- | --- |
| 1 milhão | 0,1 a 0,2 s | 1,5 a 2,1 s | 11 a 16 vezes |
| 10 milhões | 1,1 a 1,7 s | 12,9 a 20,6 s | 12 vezes |
| 50 milhões | 18 a 23 s | 74 a 111 s | 4 a 5 vezes |

O Spark ainda leva 5 segundos para ligar. A distância diminui conforme os dados crescem, mas em uma máquina só ele não passou na frente em nenhum tamanho. Ele foi feito para dividir o trabalho entre várias máquinas, quando os dados não cabem em uma. Com 1,8 milhão de linhas, este armazém está longe disso, e por isso continua no DuckDB.

O que esta medição não diz: como os dois se comparam num cluster, ou com dados maiores que a memória da máquina.
