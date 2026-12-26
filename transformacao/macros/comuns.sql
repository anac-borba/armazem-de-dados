{% macro generate_schema_name(custom_schema_name, node) %}{{ custom_schema_name or target.schema }}{% endmacro %}

{% macro momento(ms) %}to_timestamp({{ ms }} / 1000.0){% endmacro %}

{% macro hora_local(instante) %}(({{ instante }} AT TIME ZONE 'UTC') - INTERVAL 3 HOUR){% endmacro %}

{% macro chave(campos) %}left(md5(concat_ws('|', {% for c in campos %}coalesce(cast({{ c }} as varchar), ''){% if not loop.last %}, {% endif %}{% endfor %})), 16){% endmacro %}

{% macro ultima_leitura(tabela, chave) %}
select * from {{ tabela }} qualify row_number() over (partition by {{ chave }} order by _extraido_em desc) = 1
{% endmacro %}
