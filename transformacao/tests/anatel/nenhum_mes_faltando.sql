select mes_id from {{ ref('dim_mes') }} left join (select distinct mes_id, 1 as tem from {{ ref('fato_reclamacao') }}) using (mes_id) where tem is null
