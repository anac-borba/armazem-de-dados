select mudanca, repositorio, feita_em, autor from {{ source('bronze', 'github_mudancas') }}
qualify row_number() over (partition by repositorio, mudanca order by _extraido_em) = 1
