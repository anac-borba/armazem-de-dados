# 2. DuckDB e dbt

**Opções.** PostgreSQL, BigQuery ou DuckDB para guardar. Scripts soltos ou dbt para transformar.

**Decisão.** DuckDB com dbt.

**Por quê.** O DuckDB guarda por coluna, que é o que consulta analítica pede, e roda sem servidor e sem custo. O dbt dá ordem entre as tabelas, testes e documentação no mesmo lugar que o SQL.

**O que custa.** Só um processo escreve por vez e não existe permissão por tabela. Com várias pessoas usando, eu trocaria para PostgreSQL ou BigQuery. O dbt continuaria, mas funções como `arg_max` e `date_diff` teriam que ser reescritas.
