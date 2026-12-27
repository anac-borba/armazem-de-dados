select * from (values
  ('entrou_depois_de_errar', 1, 'Entrou depois de errar muito', 'crítica', 'T1078', 'Uma rede que nunca tinha entrado erra 5 vezes ou mais e entra em até 2 horas', 'Trocar a senha do painel e derrubar as sessões abertas'),
  ('senha_em_serie', 2, 'Senhas em série', 'alta', 'T1110.001', 'O Monitor bloqueou um endereço por errar 10 vezes seguidas', 'Conferir se o bloqueio segurou e se alguém entrou depois'),
  ('senha_espalhada', 3, 'Senhas espalhadas', 'alta', 'T1110', 'A mesma rede erra 10 vezes ou mais num dia sem nenhum bloqueio, porque cada endereço errou pouco', 'Bloquear a rede inteira no servidor'),
  ('insiste_no_proibido', 4, 'Insistência em dado proibido', 'alta', 'T1213', 'A mesma pessoa tem 5 consultas negadas ou mais em uma hora', 'Falar com a pessoa e conferir se o perfil dela está certo'),
  ('senha_devagar', 5, 'Senhas devagar', 'média', 'T1110', 'A mesma rede erra 20 vezes ou mais em 7 dias, sem passar de 9 em nenhum dia', 'Bloquear a rede inteira no servidor'),
  ('retirada_fora_do_normal', 6, 'Retirada fora do normal', 'média', 'T1213', 'Uma pessoa baixa num dia mais de 5 mil linhas e 10 vezes o que costuma baixar', 'Perguntar o motivo e conferir o que foi baixado'),
  ('rede_nova', 7, 'Rede nova', 'baixa', 'T1078', 'Primeira entrada certa de uma rede, depois de duas semanas de aprendizado', 'Confirmar se foi você')
) t(regra_id, ordem, nome, gravidade, tecnica, quando_avisa, o_que_fazer)
