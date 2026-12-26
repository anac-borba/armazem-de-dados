with hoje as (select cast(max(_extraido_em) as date) as dia from {{ source('bronze', 'cora_transacoes') }}),
gastos as (
  select date_trunc('month', data_id) as mes, valor, day(data_id) <= day(hoje.dia) as ate_hoje
  from {{ ref('fato_transacao') }} cross join hoje
  where natureza = 'gasto' and sentido = 'saida' and data_id <= last_day(hoje.dia)
), meses as (
  select mes, sum(valor) as fechou, coalesce(sum(valor) filter (where ate_hoje), 0) as gasto_ate_o_dia, coalesce(sum(valor) filter (where not ate_hoje), 0) as resto from gastos group by 1
), com_media as (
  select *, avg(resto) over (order by mes rows between 3 preceding and 1 preceding) as resto_costuma, row_number() over (order by mes) as ordem from meses
)
select strftime(mes, '%Y-%m') as ano_mes, day(hoje.dia) as dia, round(gasto_ate_o_dia, 2) as gasto_ate_o_dia, round(gasto_ate_o_dia + resto_costuma, 2) as previsto,
  case when mes < date_trunc('month', hoje.dia) then round(fechou, 2) end as fechou
from com_media cross join hoje where ordem > 3
