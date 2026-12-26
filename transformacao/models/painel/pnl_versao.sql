with n as (
  select v.versao_id, count(o.evento_id) as erros, count(distinct o.pessoa) as pessoas, count(distinct o.erro_id) as tipos
  from {{ ref('dim_versao') }} v left join {{ ref('fato_ocorrencia') }} o on o.versao_id = v.versao_id and o.ocorrido_em < v.publicada_em + interval 7 day
  where v.projeto_id is not null group by 1
), fim as (select max(ocorrido_em) as ate from {{ ref('fato_ocorrencia') }}),
por_dia as (
  select p.nome as projeto, v.*, n.erros, n.pessoas, n.tipos,
    least(7, date_diff('hour', v.publicada_em, least(coalesce(v.saiu_em, fim.ate), fim.ate)) / 24.0) as dias
  from {{ ref('dim_versao') }} v join n using (versao_id) join {{ ref('dim_projeto') }} p using (projeto_id) cross join fim
)
select projeto_id, projeto, versao, ordem, cast({{ hora_local('publicada_em') }} as date) as publicada, atual, erros, pessoas, tipos, round(dias, 1) as dias,
  round(erros / greatest(dias, 1), 1) as erros_por_dia, lag(round(erros / greatest(dias, 1), 1)) over (partition by projeto_id order by ordem) as antes
from por_dia
