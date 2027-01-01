{{ config(schema='prata') }}
with corte as (select min(ano * 100 + mes) as desde from {{ source('anatel', 'anatel_reclamacoes') }} where _arquivo = 'atual'
), origem as (
  select * from {{ source('anatel', 'anatel_reclamacoes') }}
  where _arquivo = 'atual' or ano * 100 + mes < (select desde from corte)
), codigos as (select uf, cidade, min(municipio) as municipio from origem where municipio is not null and cidade is not null group by all)
select make_date(o.ano, o.mes, 1) as mes_id, o.extraido_em, o.uf, o.cidade, coalesce(o.municipio, k.municipio) as municipio,
  c.canal, o.condicao, t.tipo, s.servico,
  coalesce(e.empresa, trim(regexp_replace(upper(o.empresa), '[?]+$', ''))) as empresa,
  a.tema, o.assunto, o.problema, o.quantidade
from origem o
left join codigos k on o.municipio is null and k.uf = o.uf and k.cidade = o.cidade
left join {{ ref('anatel_canais') }} c on c.veio = lower(o.canal)
left join {{ ref('anatel_tipos') }} t on t.veio = lower(o.tipo)
left join {{ ref('anatel_servicos') }} s on s.veio = lower(o.servico)
left join {{ ref('anatel_empresas') }} e on e.veio = upper(o.empresa)
left join {{ ref('anatel_assuntos') }} a on a.veio = lower(o.assunto)
