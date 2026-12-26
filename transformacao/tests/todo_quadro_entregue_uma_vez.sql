select tarefa_id from {{ ref('fato_tentativa') }} where resultado = 'concluida' group by 1 having count(*) > 1
