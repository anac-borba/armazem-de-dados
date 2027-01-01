{{ config(schema='ouro') }}
select cast(d as date) as mes_id, year(d)::integer as ano, month(d)::integer as mes, strftime(d, '%Y-%m') as ano_mes, day(last_day(d))::integer as dias
from (select unnest(generate_series((select min(mes_id) from {{ ref('prt_reclamacoes') }})::timestamp, (select max(mes_id) from {{ ref('prt_reclamacoes') }})::timestamp, interval 1 month)) as d)
