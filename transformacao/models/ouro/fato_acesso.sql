select acesso_id, cast({{ hora_local('primeiro_em') }} as date) as data_id, tipo, rede, navegador, primeiro_em, ultimo_em, vezes from {{ ref('prt_acessos') }}
