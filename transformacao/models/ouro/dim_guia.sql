select guia_id, titulo, modulo as modulo_id, atualizado_em from ({{ ultima_leitura(source('bronze', 'corpora_guias'), 'guia_id') }})
union all select 'sem_guia', 'Nenhum guia encontrado', 'sem_modulo', null
