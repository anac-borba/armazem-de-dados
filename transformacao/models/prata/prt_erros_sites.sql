with leituras as (
  select *, lag(vezes, 1, 0) over (partition by erro order by _extraido_em) as antes from {{ source('bronze', 'sites_erros') }}
)
select erro, site, tipo, situacao, pessoas, primeira_vez_em, ultima_vez_em, resolvido_em, voltou_em, _extraido_em as lido_em,
  case when vezes >= antes then vezes - antes else vezes end as vezes_novas
from leituras
