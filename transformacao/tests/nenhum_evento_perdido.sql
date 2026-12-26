select e.erro_id, e.ocorrencias, coalesce(n.guardadas, 0) + coalesce(q.recusadas, 0) as no_armazem
from {{ ref('prt_erros') }} e
left join (select erro_id, count(*) as guardadas from {{ ref('fato_ocorrencia') }} group by 1) n using (erro_id)
left join (
  select cast(linha ->> 'erro_id' as bigint) as erro_id, count(distinct linha ->> 'evento_id') as recusadas
  from {{ source('bronze', 'quarentena') }} where tabela = 'eventos' and linha ->> 'erro_id' is not null group by 1
) q using (erro_id)
where abs(e.ocorrencias - coalesce(n.guardadas, 0) - coalesce(q.recusadas, 0)) > (select count(*) from {{ source('bronze', 'quarentena') }} where motivo like '%sem erro_id%')
