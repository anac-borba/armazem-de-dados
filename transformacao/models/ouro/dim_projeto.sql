select projeto_id, nome, endereco, cast({{ hora_local(momento('criado_em')) }} as date) as desde
from ({{ ultima_leitura(source('bronze', 'monitor_projetos'), 'projeto_id') }})
