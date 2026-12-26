select modulo as modulo_id, nome from ({{ ultima_leitura(source('bronze', 'corpora_modulos'), 'modulo') }})
union all select 'sem_modulo', 'Sem módulo'
