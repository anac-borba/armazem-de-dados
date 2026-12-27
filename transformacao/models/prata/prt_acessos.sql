select acesso_id, tipo, rede, coalesce(navegador, 'Outro') as navegador, {{ momento('primeiro') }} as primeiro_em, {{ momento('ultimo') }} as ultimo_em, vezes
from ({{ ultima_leitura(source('bronze', 'monitor_acessos'), 'acesso_id') }})
