select distinct {{ chave(['navegador', 'sistema']) }} as navegador_id, coalesce(navegador, 'Outro') as navegador, navegador_nome as familia, sistema,
  sistema in ('iOS', 'Android') as celular
from {{ ref('prt_eventos') }}
