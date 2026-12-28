with erros as (
  select erro, arg_max(site, lido_em) as site, arg_max(tipo, lido_em) as tipo, arg_max(situacao, lido_em) as situacao, max(pessoas) as pessoas,
    min(primeira_vez_em) as primeira_vez_em, max(ultima_vez_em) as ultima_vez_em, max(resolvido_em) as resolvido_em, max(voltou_em) is not null as voltou, sum(vezes_novas) as vezes
  from {{ ref('prt_erros_sites') }} group by erro
),
sites as (select site, arg_max(repositorio, lido_em) as repositorio, arg_max(nome, lido_em) as nome from {{ ref('prt_leituras_sites') }} group by site),
publicacoes as (select repositorio_id, entrega_id, publicada_em from {{ ref('fato_entrega') }} where publicada_em is not null),
juntos as (
  select e.*, s.repositorio, s.nome, p.entrega_id, p.publicada_em, e.primeira_vez_em - p.publicada_em <= interval 24 hour as logo_depois
  from erros e join sites s using (site) asof left join publicacoes p on s.repositorio = p.repositorio_id and e.primeira_vez_em >= p.publicada_em
)
select erro as erro_id, repositorio as repositorio_id, cast({{ hora_local('primeira_vez_em') }} as date) as data_id, case when logo_depois then entrega_id end as entrega_id,
  nome as site, tipo, situacao, cast(vezes as bigint) as vezes, pessoas, primeira_vez_em, ultima_vez_em, resolvido_em, voltou,
  case when logo_depois then round(epoch(primeira_vez_em - publicada_em) / 60, 2) end as minutos_depois
from juntos
