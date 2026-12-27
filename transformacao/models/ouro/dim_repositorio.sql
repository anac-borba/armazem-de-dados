select repositorio as repositorio_id, repositorio as nome, min(feita_em) as primeira_mudanca_em, count(*) as mudancas from {{ ref('prt_mudancas') }} group by repositorio
