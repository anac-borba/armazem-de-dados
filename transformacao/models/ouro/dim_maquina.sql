select maquina_id, maquina, coalesce(placa, 'desconhecida') as placa from ({{ ultima_leitura(source('bronze', 'render_maquinas'), 'maquina_id') }})
