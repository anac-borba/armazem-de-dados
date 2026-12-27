select 1 from (select count(*) as n from {{ ref('fato_execucao') }}) f, (select count(distinct (execucao_id, tentativa)) as n from {{ source('bronze', 'github_execucoes') }}) b where f.n <> b.n
