select 1 from (select sum(vezes) as n from {{ ref('fato_acesso') }}) f,
  (select sum(n) as n from (select max(vezes) as n from {{ source('bronze', 'monitor_acessos') }} group by acesso_id)) b where f.n <> b.n
