with mudancas as (
  select estabelecimento, nome, categoria, _extraido_em, lag(categoria) over (partition by estabelecimento order by _extraido_em) as antes
  from {{ source('bronze', 'cora_estabelecimentos') }}
)
select estabelecimento, nome, categoria, antes,
  case when antes is null then date '1900-01-01' else cast(_extraido_em as date) end as vale_de,
  coalesce(lead(cast(_extraido_em as date)) over (partition by estabelecimento order by _extraido_em), date '9999-12-31') as vale_ate
from mudancas where antes is null or antes <> categoria
