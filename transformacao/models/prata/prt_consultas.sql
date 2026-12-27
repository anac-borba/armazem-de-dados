select consulta_id, {{ momento('quando') }} as feita_em, quem, perfil, tabelas, resultado, motivo, linhas
from {{ source('bronze', 'armazem_consultas') }}
qualify row_number() over (partition by consulta_id order by _extraido_em) = 1
