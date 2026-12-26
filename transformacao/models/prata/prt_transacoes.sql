with leituras as (
  select _extraido_em, min(data) as desde from {{ source('bronze', 'cora_transacoes') }} group by 1
), ultimas as (
  {{ ultima_leitura(source('bronze', 'cora_transacoes'), 'transacao_id') }}
)
select u.*, exists (select 1 from leituras l where l._extraido_em > u._extraido_em and u.data >= l.desde) as sumiu_da_origem
from ultimas u
