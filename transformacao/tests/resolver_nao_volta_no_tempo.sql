select ciclo_id from {{ ref('fato_ciclo_erro') }} where resolvido_em < aberto_em
