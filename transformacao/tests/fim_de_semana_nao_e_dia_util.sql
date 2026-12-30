select data_id from {{ ref('dim_data') }} where dia_util = (dia_nome in ('sábado', 'domingo'))
