select * from (select count(*) as ruins from {{ source('anatel', 'anatel_quarentena') }}) where ruins > 0.001 * (select count(*) from {{ source('anatel', 'anatel_reclamacoes') }})
