with marcos as (
  select erro_id, 'abriu' as marco, min(primeira_vez) as em from {{ source('bronze', 'monitor_erros') }} group by 1
  union
  select erro_id, 'abriu', voltou_em from {{ source('bronze', 'monitor_erros') }} where voltou_em is not null
  union
  select erro_id, 'fechou', resolvido_em from {{ source('bronze', 'monitor_erros') }} where resolvido_em is not null
), seguidos as (
  select *, lead(marco) over quem as proximo, lead(em) over quem as proximo_em, lag(marco) over quem as anterior
  from marcos window quem as (partition by erro_id order by em, marco)
)
select erro_id, row_number() over (partition by erro_id order by em) as ciclo, {{ momento('em') }} as aberto_em,
  case when proximo = 'fechou' then {{ momento('proximo_em') }} end as resolvido_em
from seguidos where marco = 'abriu' and anterior is distinct from 'abriu'
