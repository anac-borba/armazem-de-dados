{{ config(schema='ouro') }}
select r.mes_id, coalesce(r.municipio, '0') as municipio_id, e.empresa_id, p.problema_id, c.contato_id, sum(r.quantidade)::integer as quantidade
from {{ ref('prt_reclamacoes') }} r
join {{ ref('dim_empresa') }} e on e.nome = r.empresa
join {{ ref('dim_problema') }} p on p.assunto_chave = lower(r.assunto) and p.problema_chave = lower(r.problema)
join {{ ref('dim_contato') }} c on c.tipo = r.tipo and c.canal = r.canal and c.condicao = r.condicao and c.servico = r.servico
group by all
order by mes_id, municipio_id
