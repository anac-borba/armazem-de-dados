# 4. O histórico sai dos retratos, e não do dbt snapshot

**Situação.** A categoria de um estabelecimento muda, e o relatório do mês passado não pode mudar junto. Isso pede uma dimensão com histórico (SCD tipo 2).

**Opções.** O `dbt snapshot`, que compara a tabela de hoje com a de ontem e vai acumulando, ou calcular os períodos a partir dos retratos que a bronze já guarda.

**Decisão.** Calcular a partir dos retratos.

**Por quê.** O `snapshot` só sabe o que viu no dia em que rodou. Se a tabela dele se perder, o histórico se perde. Aqui dá para apagar tudo da prata para frente e montar de novo com o mesmo resultado, e um teste confere isso.

**O que custa.** A bronze precisa guardar todos os retratos pelo prazo do contrato.
