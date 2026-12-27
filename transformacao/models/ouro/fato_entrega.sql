with rodadas as (
  select repositorio, mudanca, min(mudanca_em) as feita_em, min(comecou_em) as comecou_em,
    min(terminou_em) filter (where tipo = 'publicação' and resultado = 'passou') as publicada_em,
    count(*) as rodadas, bool_or(resultado = 'falhou') as falhou
  from {{ ref('prt_execucoes') }}
  where ramo = 'main' and evento in ('push', 'dynamic') and tipo in ('teste', 'publicação', 'segurança') group by all
)
select {{ chave(['repositorio', 'mudanca']) }} as entrega_id, repositorio as repositorio_id, cast({{ hora_local('comecou_em') }} as date) as data_id, left(mudanca, 7) as mudanca,
  feita_em, publicada_em, round(epoch(publicada_em - feita_em) / 60, 2) as minutos, rodadas, falhou
from rodadas
