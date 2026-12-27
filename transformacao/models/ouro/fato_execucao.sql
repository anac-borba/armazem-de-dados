select {{ chave(['execucao_id', 'tentativa']) }} as execucao_chave, repositorio as repositorio_id, cast({{ hora_local('terminou_em') }} as date) as data_id,
  fluxo, tipo, evento, ramo = 'main' and evento <> 'pull_request' as no_principal, tentativa, resultado, comecou_em, terminou_em, minutos
from {{ ref('prt_execucoes') }}
