select tipo, ocorrido_em, {{ hora_local('ocorrido_em') }} as ocorrido_local, pergunta_marca, confianca, guia_id, coalesce(modulo, 'sem_modulo') as modulo, avaliacao, _extraido_em
from {{ source('bronze', 'corpora_uso') }}
qualify row_number() over (partition by tipo, ocorrido_em, pergunta_marca, guia_id order by _extraido_em) = 1
