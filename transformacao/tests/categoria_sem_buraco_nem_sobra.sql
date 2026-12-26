select a.estabelecimento from {{ ref('dim_estabelecimento') }} a join {{ ref('dim_estabelecimento') }} b using (estabelecimento)
where a.estabelecimento_id <> b.estabelecimento_id and a.vale_de < b.vale_ate and b.vale_de < a.vale_ate
union all
select estabelecimento from {{ ref('dim_estabelecimento') }} group by 1 having count(*) filter (where atual) <> 1
