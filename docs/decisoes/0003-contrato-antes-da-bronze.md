# 3. O contrato é conferido na entrada

**Situação.** O costume é aceitar tudo na camada bruta e descobrir o problema depois, no painel.

**Decisão.** Cada tabela tem um contrato em YAML, e a carga obedece a ele. Se o formato mudou, a carga para. Se uma linha está errada, ela vai para a quarentena com o motivo e o resto segue.

**Por quê.** São dois problemas diferentes. Campo novo ou sumido quer dizer que a origem mudou, e continuar esconderia isso. Uma linha ruim entre milhares não pode derrubar o dia inteiro. Há um teste que falha se a quarentena passar de 1%.

**O que custa.** Mudar a origem exige mudar o contrato antes. É de propósito.
