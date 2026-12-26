{{ config(materialized='incremental', unique_key='evento_id', incremental_strategy='delete+insert', on_schema_change='fail') }}
select e.evento_id, cast(e.ocorrido_local as date) as data_id, cast(hour(e.ocorrido_local) as integer) as hora, e.ocorrido_em, e.erro_id, e.projeto_id,
  coalesce(v.versao_id, 'sem_versao') as versao_id, {{ chave(['e.navegador', 'e.sistema']) }} as navegador_id, e.modulo as modulo_id, e.pessoa, e._extraido_em as extraido_em
from {{ ref('prt_eventos') }} e
left join {{ ref('dim_versao') }} v on v.projeto_id = e.projeto_id and v.versao = e.versao
{% if is_incremental() %}
where e._extraido_em >= (select coalesce(max(extraido_em), timestamptz '1970-01-01') - interval 1 day from {{ this }})
{% endif %}
