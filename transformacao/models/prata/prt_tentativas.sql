with passos as (
  select *, lead(situacao) over tarefa as fim, lead(instante) over tarefa as fim_em, lead(erro) over tarefa as motivo
  from {{ source('bronze', 'render_mudancas_tarefas') }} window tarefa as (partition by tarefa_id order by n)
)
select n as tentativa_id, tarefa_id, trabalho_id, tentativa, maquina_id, instante as comecou_em, fim_em as terminou_em,
  quadro_final - quadro_inicial + 1 as quadros, case when fim = 'done' then 'concluida' when fim in ('pending', 'failed') then 'falhou' when fim = 'canceled' then 'cancelada' else 'em andamento' end as resultado,
  case when fim in ('pending', 'failed') then motivo end as motivo
from passos where situacao = 'leased'
