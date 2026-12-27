select cast(d as date) as data_id, cast(year(d) as integer) as ano, cast(month(d) as integer) as mes, strftime(d, '%Y-%m') as ano_mes,
  cast(date_trunc('week', d) as date) as semana, cast(isodow(d) as integer) as dia_semana,
  (['segunda', 'terça', 'quarta', 'quinta', 'sexta', 'sábado', 'domingo'])[isodow(d)] as dia_nome, isodow(d) < 6 as dia_util
from range(timestamp '2025-12-01', timestamp '2031-01-01', interval 1 day) t(d)
