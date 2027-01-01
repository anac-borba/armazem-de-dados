{{ config(schema='ouro') }}
select m.*, p.pessoas
from (select municipio as municipio_id, arg_max(cidade, mes_id) as nome, arg_max(uf, mes_id) as uf from {{ ref('prt_reclamacoes') }} where municipio is not null group by 1) m
left join {{ source('anatel', 'ibge_populacao') }} p on p.municipio = m.municipio_id
union all select '0', 'Não informado', null, null
