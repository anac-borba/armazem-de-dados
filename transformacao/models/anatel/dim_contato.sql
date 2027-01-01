{{ config(schema='ouro') }}
select (row_number() over (order by tipo, canal, condicao, servico))::integer as contato_id, tipo, canal, condicao, servico
from {{ ref('prt_reclamacoes') }} group by tipo, canal, condicao, servico
