with erradas as (
  select rede, data_id, sum(vezes) filter (where tipo = 'recusado') as n, count(*) filter (where tipo = 'bloqueado') as bloqueios, max(ultimo_em) as visto_em
  from {{ ref('fato_acesso') }} where tipo <> 'entrou' group by all
), janela as (
  select *, sum(n) over w as na_semana, max(n) over w as pior_dia
  from erradas window w as (partition by rede order by data_id range between interval 6 day preceding and current row)
), entradas as (
  select e.rede, e.data_id, e.primeiro_em, (select coalesce(sum(r.vezes), 0) from {{ ref('fato_acesso') }} r
    where r.tipo = 'recusado' and r.rede = e.rede and r.ultimo_em between e.primeiro_em - interval 2 hour and e.primeiro_em) as erros_antes
  from {{ ref('fato_acesso') }} e where e.tipo = 'entrou' qualify row_number() over (partition by e.rede order by e.primeiro_em) = 1
), por_dia as (
  select quem, data_id, sum(linhas) as linhas, max(feita_em) as visto_em from {{ ref('fato_consulta') }} group by all
), costume as (
  select *, median(linhas) over w as normal, count(*) over w as dias
  from por_dia window w as (partition by quem order by data_id range between interval 30 day preceding and interval 1 day preceding)
), achados as (
  select case when bloqueios > 0 then 'senha_em_serie' else 'senha_espalhada' end as regra_id, data_id, visto_em, rede as origem, n as vezes from erradas where n >= 10 or bloqueios > 0
  union all
  select 'senha_devagar', data_id, visto_em, rede, na_semana from janela where na_semana >= 20 and pior_dia < 10
    qualify coalesce(data_id - lag(data_id) over (partition by rede order by data_id), 99) > 7
  union all
  select 'entrou_depois_de_errar', data_id, primeiro_em, rede, erros_antes from entradas where erros_antes >= 5
  union all
  select 'rede_nova', data_id, primeiro_em, rede, 1 from entradas where erros_antes < 5 and data_id > (select min(data_id) + 14 from {{ ref('fato_acesso') }})
  union all
  select 'insiste_no_proibido', min(data_id), max(feita_em), quem, count(*) from {{ ref('fato_consulta') }} where resultado = 'negada' group by quem, date_trunc('hour', feita_em) having count(*) >= 5
  union all
  select 'retirada_fora_do_normal', data_id, visto_em, quem, linhas from costume where dias >= 5 and linhas > 5000 and linhas > 10 * normal
)
select {{ chave(['regra_id', 'origem', 'visto_em']) }} as alerta_id, regra_id, data_id, visto_em, origem, cast(vezes as bigint) as vezes from achados
