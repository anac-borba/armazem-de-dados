{% set tabelas = ['fato_ocorrencia', 'fato_uso_guia', 'fato_tentativa', 'fato_acesso', 'fato_consulta', 'fato_execucao'] %}
with contagem as (
  {% for t in tabelas %}select '{{ t }}' as tabela, data_id, count(*) as linhas from {{ ref(t) }} group by all{% if not loop.last %}
  union all {% endif %}{% endfor %}
), periodo as (select tabela, min(data_id) as de, max(data_id) as ate from contagem group by tabela
), dias as (
  select p.tabela, d.data_id, d.dia_util, coalesce(c.linhas, 0) as linhas
  from periodo p join {{ ref('dim_data') }} d on d.data_id between p.de and p.ate left join contagem c on c.tabela = p.tabela and c.data_id = d.data_id
), costume as (
  select *, median(linhas) over antes as esperado, mad(linhas) over antes as varia, count(*) over antes as dias_antes
  from dias window antes as (partition by tabela, dia_util order by data_id range between interval 56 day preceding and interval 1 day preceding)
), medida as (
  select *, abs(linhas - esperado) / greatest(1.4826 * varia, 0.1 * esperado, 2) as desvio from costume where dias_antes >= 10
)
select {{ chave(['tabela', 'data_id']) }} as anomalia_id, tabela, data_id, linhas, cast(esperado as double) as esperado, round(desvio, 1)::double as desvio,
  case when linhas = 0 then 'parou de chegar' when linhas > esperado then 'muito acima' else 'muito abaixo' end as tipo
from medida where esperado > 0 and desvio > 6 and abs(linhas - esperado) >= 10
