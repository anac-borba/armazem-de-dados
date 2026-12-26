select t.transacao_id, t.data as data_id, case when t.natureza = 'interna' then 'interna' else e.estabelecimento_id end as estabelecimento_id, t.sentido, t.natureza, t.conta, coalesce(t.meio, 'Outro') as meio, t.situacao, t.valor, t.parcela, t.parcelas
from {{ ref('prt_transacoes') }} t
left join {{ ref('dim_estabelecimento') }} e on e.estabelecimento = t.estabelecimento and t.data >= e.vale_de and t.data < e.vale_ate
where not t.sumiu_da_origem
