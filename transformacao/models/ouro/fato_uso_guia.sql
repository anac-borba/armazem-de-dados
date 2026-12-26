select {{ chave(['tipo', 'ocorrido_em', 'pergunta_marca', 'guia_id']) }} as uso_id, cast(ocorrido_local as date) as data_id, cast(hour(ocorrido_local) as integer) as hora,
  coalesce(guia_id, 'sem_guia') as guia_id, modulo as modulo_id, tipo, pergunta_marca, confianca, cast(avaliacao as integer) as avaliacao
from {{ ref('prt_uso') }}
