select 1 from (select sum(erros) as n from {{ ref('pnl_modulo_dia') }}) p, (select count(*) as n from {{ ref('fato_ocorrencia') }}) f where p.n <> f.n
union all
select 1 from (select sum(gasto) as n from {{ ref('pnl_gasto_mes') }}) p, (select sum(valor) as n from {{ ref('fato_transacao') }} where natureza = 'gasto' and sentido = 'saida') f where abs(p.n - f.n) > 0.01
