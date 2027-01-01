{{ config(severity='warn') }}
select nome from {{ ref('dim_empresa') }} where regexp_matches(nome, '[€åµΜÖÒ�]|XÇO\b|Ç[BCDFGLMNPQRSTVXZ]|Ç\b')
