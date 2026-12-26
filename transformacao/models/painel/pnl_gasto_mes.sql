with g as (
  select d.ano_mes, coalesce(e.categoria, 'Sem categoria') as categoria, sum(t.valor) as gasto
  from {{ ref('fato_transacao') }} t join {{ ref('dim_data') }} d using (data_id) left join {{ ref('dim_estabelecimento') }} e using (estabelecimento_id)
  where t.natureza = 'gasto' and t.sentido = 'saida' group by all
), grade as (select m.ano_mes, c.categoria from (select distinct ano_mes from g) m cross join (select distinct categoria from g) c)
select ano_mes, categoria, coalesce(gasto, 0) as gasto,
  round(avg(coalesce(gasto, 0)) over (partition by categoria order by ano_mes rows between 3 preceding and 1 preceding), 2) as media_tres_meses
from grade left join g using (ano_mes, categoria)
