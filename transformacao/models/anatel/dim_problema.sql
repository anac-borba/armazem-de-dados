{{ config(schema='ouro') }}
select (row_number() over (order by lower(assunto), lower(problema)))::integer as problema_id, lower(assunto) as assunto_chave, lower(problema) as problema_chave,
  any_value(tema) as tema, arg_max(assunto, mes_id) as assunto, arg_max(problema, mes_id) as problema
from {{ ref('prt_reclamacoes') }} group by lower(assunto), lower(problema)
