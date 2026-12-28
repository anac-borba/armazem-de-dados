select {{ chave(['repositorio', 'site', 'dia']) }} as vigia_id, repositorio as repositorio_id, dia as data_id, nome as site, erros, leituras
from (
  select *, cast({{ hora_local('lido_em') }} as date) as dia, count(*) over (partition by site, dia) as leituras from {{ ref('prt_leituras_sites') }}
  qualify row_number() over (partition by site, dia order by lido_em desc) = 1
)
