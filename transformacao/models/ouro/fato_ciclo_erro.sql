select {{ chave(['c.erro_id', 'c.ciclo']) }} as ciclo_id, c.erro_id, cast(c.ciclo as integer) as ciclo, e.projeto_id, e.modulo_id,
  cast({{ hora_local('c.aberto_em') }} as date) as data_id, cast({{ hora_local('c.resolvido_em') }} as date) as resolvido_data_id,
  c.aberto_em, c.resolvido_em, round(date_diff('minute', c.aberto_em, c.resolvido_em) / 60.0, 1)::double as horas_ate_resolver, c.ciclo > 1 as voltou
from {{ ref('prt_ciclos_erro') }} c join {{ ref('dim_erro') }} e using (erro_id)
