select site, nome, repositorio, erros, _extraido_em as lido_em from {{ source('bronze', 'sites_leituras') }}
qualify row_number() over (partition by site, _extraido_em order by nome) = 1
