{{ config(schema='ouro') }}
select (row_number() over (order by empresa))::integer as empresa_id, empresa as nome, min(mes_id) as desde, max(mes_id) as ate
from {{ ref('prt_reclamacoes') }} group by empresa
