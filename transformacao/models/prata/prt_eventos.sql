select
  evento_id, erro_id, projeto_id, {{ momento('ocorrido_em') }} as ocorrido_em, {{ hora_local(momento('ocorrido_em')) }} as ocorrido_local,
  versao, coalesce(nullif(regexp_extract(navegador, '^[A-Za-zÀ-ú ]+'), ''), 'Outro') as navegador_nome, navegador, coalesce(sistema, 'Outro') as sistema,
  pessoa, coalesce(modulo, 'sem_modulo') as modulo, _extraido_em
from {{ source('bronze', 'monitor_eventos') }}
qualify row_number() over (partition by evento_id order by _extraido_em) = 1
