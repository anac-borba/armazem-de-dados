with erros as (select data_id, modulo_id, count(*) as erros, count(distinct pessoa) as pessoas from {{ ref('fato_ocorrencia') }} group by all),
perguntas as (select data_id, modulo_id, count(*) as perguntas from {{ ref('fato_uso_guia') }} where tipo = 'pergunta' group by all),
grade as (
  select d.data_id, m.modulo_id, m.nome as modulo from {{ ref('dim_data') }} d cross join {{ ref('dim_modulo') }} m
  where d.data_id between (select min(data_id) from erros) and (select max(data_id) from erros)
)
select g.*, coalesce(e.erros, 0) as erros, coalesce(e.pessoas, 0) as pessoas, coalesce(p.perguntas, 0) as perguntas
from grade g left join erros e using (data_id, modulo_id) left join perguntas p using (data_id, modulo_id)
