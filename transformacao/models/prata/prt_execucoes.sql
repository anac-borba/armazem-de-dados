select execucao_id, tentativa, repositorio, fluxo, evento, ramo, mudanca, mudanca_em, comecou_em, terminou_em,
  case when fluxo in ('Dependabot', 'triagem') then 'robô'
    when fluxo like 'Publicar pacote%' or fluxo like 'Publicar o SDK%' or fluxo in ('Publicar extensão', 'Publicar na AWS', 'release') then 'pacote'
    when evento <> 'pull_request' and (fluxo like 'Publicar%' or fluxo in ('pages build and deployment', 'web', 'Armazém')) then 'publicação'
    when fluxo in ('CodeQL', 'Scorecard', 'Segurança', 'Verificar segredos e bibliotecas') then 'segurança'
    else 'teste' end as tipo,
  case resultado when 'success' then 'passou' when 'failure' then 'falhou' when 'timed_out' then 'falhou' when 'startup_failure' then 'falhou' else 'cancelada' end as resultado,
  round(epoch(terminou_em - comecou_em) / 60, 2) as minutos
from {{ source('bronze', 'github_execucoes') }}
qualify row_number() over (partition by execucao_id, tentativa order by _extraido_em) = 1
