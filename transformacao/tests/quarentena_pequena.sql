select fonte, tabela, sum(recusadas) as recusadas, sum(linhas) as linhas from {{ source('bronze', '_lotes') }} group by 1, 2 having sum(recusadas) > 0.01 * sum(linhas)
