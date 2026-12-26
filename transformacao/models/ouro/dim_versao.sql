with v as (
  select projeto_id, versao, {{ momento('publicada_em') }} as em from ({{ ultima_leitura(source('bronze', 'monitor_versoes'), 'projeto_id, versao') }})
)
select {{ chave(['projeto_id', 'versao']) }} as versao_id, projeto_id, versao, cast(row_number() over quem as integer) as ordem, em as publicada_em,
  lead(em) over quem as saiu_em, lag(versao) over quem as versao_anterior, row_number() over (partition by projeto_id order by em desc) = 1 as atual
from v window quem as (partition by projeto_id order by em)
union all select 'sem_versao', null, 'sem versão', 0, null, null, null, false
