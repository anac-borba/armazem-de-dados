with crise as (
  select modulo_id, modulo, data_id, erros, perguntas,
    median(erros) over (partition by modulo_id order by data_id rows between 21 preceding and 1 preceding) as erros_normal,
    avg(perguntas) over (partition by modulo_id order by data_id rows between 21 preceding and 1 preceding) as perguntas_normal
  from {{ ref('pnl_modulo_dia') }} where modulo_id <> 'sem_modulo'
), dias as (
  select *, erros > 60 and erros > 4 * greatest(erros_normal, 5) as fora from crise
)
select modulo_id, modulo, min(data_id) as de, max(data_id) as ate, count(*) as dias, sum(erros) as erros, sum(perguntas) as perguntas,
  round(sum(perguntas) - min(perguntas_normal) * count(*)) as perguntas_a_mais
from (select *, data_id - cast(row_number() over (partition by modulo_id order by data_id) as integer) as bloco from dias where fora)
group by modulo_id, modulo, bloco
