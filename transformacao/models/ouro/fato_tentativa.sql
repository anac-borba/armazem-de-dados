select t.tentativa_id, cast({{ hora_local('t.comecou_em') }} as date) as data_id, t.trabalho_id, t.tarefa_id, t.maquina_id, t.tentativa, t.resultado, t.motivo,
  case when t.resultado = 'concluida' then t.quadros else 0 end as quadros_prontos, round(date_diff('millisecond', t.comecou_em, t.terminou_em) / 1000.0, 1)::double as segundos
from {{ ref('prt_tentativas') }} t where t.resultado <> 'em andamento'
