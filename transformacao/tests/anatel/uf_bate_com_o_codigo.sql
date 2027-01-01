select left(municipio_id, 2) as estado, count(distinct uf) as ufs from {{ ref('dim_municipio') }} where municipio_id <> '0' group by 1 having ufs <> 1
