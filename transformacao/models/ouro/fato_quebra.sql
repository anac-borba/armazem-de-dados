with rodadas as (
  select repositorio, fluxo, tipo, resultado, terminou_em, lag(resultado, 1, 'passou') over por_fluxo as anterior,
    min(case when resultado = 'passou' then terminou_em end) over (por_fluxo rows between 1 following and unbounded following) as consertada_em
  from {{ ref('prt_execucoes') }}
  where ramo = 'main' and evento <> 'pull_request' and tipo in ('teste', 'publicação', 'segurança') and resultado in ('passou', 'falhou')
  window por_fluxo as (partition by repositorio, fluxo order by terminou_em, execucao_id, tentativa)
)
select {{ chave(['repositorio', 'fluxo', 'terminou_em']) }} as quebra_id, repositorio as repositorio_id, cast({{ hora_local('terminou_em') }} as date) as data_id, fluxo, tipo,
  terminou_em as quebrou_em, consertada_em, round(epoch(consertada_em - terminou_em) / 60, 2) as minutos
from rodadas where resultado = 'falhou' and anterior = 'passou'
