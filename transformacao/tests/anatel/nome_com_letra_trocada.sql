{{ config(severity='warn') }}
select nome from {{ ref('dim_empresa') }} where regexp_matches(nome, '[€åµΜÖÒ�]|ÇO\b|Ç[BCDFGLMNPQRSTVXZ]|Ç\b')
