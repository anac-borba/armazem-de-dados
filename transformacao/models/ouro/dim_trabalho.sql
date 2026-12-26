select trabalho_id, cena, situacao, criado_em, terminado_em from ({{ ultima_leitura(source('bronze', 'render_trabalhos'), 'trabalho_id') }})
