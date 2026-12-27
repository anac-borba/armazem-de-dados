select consulta_id, cast({{ hora_local('feita_em') }} as date) as data_id, feita_em, quem, perfil, tabelas, resultado, motivo, linhas from {{ ref('prt_consultas') }}
