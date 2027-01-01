with origem as (
  select ano, mes, sum(quantidade) filter (_arquivo = 'antiga') as antiga, sum(quantidade) filter (_arquivo = 'atual') as atual from {{ source('anatel', 'anatel_reclamacoes') }} group by all
), fato as (select mes_id, sum(quantidade) as quantidade from {{ ref('fato_reclamacao') }} group by 1)
select * from origem full join fato on mes_id = make_date(ano, mes, 1) where quantidade is distinct from coalesce(atual, antiga)
