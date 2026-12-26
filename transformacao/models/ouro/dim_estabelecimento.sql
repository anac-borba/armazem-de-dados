select {{ chave(['estabelecimento', 'vale_de']) }} as estabelecimento_id, estabelecimento, nome, categoria, antes as categoria_anterior,
  vale_de, vale_ate, vale_ate = date '9999-12-31' as atual
from {{ ref('prt_estabelecimentos') }}
union all select 'interna', 'movimentação interna', 'Entre as próprias contas', 'Interna', null, date '1900-01-01', date '9999-12-31', true
