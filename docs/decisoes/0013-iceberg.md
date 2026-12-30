# 13. Cópia do modelo em Iceberg

**Situação:** aceita em dezembro de 2026

## Contexto

O banco é um arquivo do DuckDB. Só o DuckDB lê, e cada montagem apaga a anterior. Não dava para responder "quanto este número dizia na semana passada?".

## Opções

1. **Guardar uma cópia do banco por dia.** Fácil, mas repete tudo, mesmo o que não mudou.
2. **Trocar o DuckDB por um lago.** O dbt e os testes teriam que ser refeitos.
3. **Continuar no DuckDB e publicar o resultado em Iceberg**, um formato aberto que Spark, Trino, Snowflake e BigQuery também leem.

## Decisão

A terceira. Depois da montagem, cada fato é comparado mês a mês com o que já está no lago, e só os meses que mudaram são regravados. Uma tabela igual não ganha versão nova. O lago ocupa 2,2 MB, e o banco, 27 MB.

## Consequências

- Uma coluna nova ou retirada não quebra as versões antigas. Cada uma é lida com as colunas que tinha.
- Histórico e LGPD puxam para lados opostos: quem pediu para ser esquecido continuaria nas versões velhas. Por isso `esquecer` joga fora o histórico das tabelas em que a pessoa estava.
- Versões com mais de 90 dias saem com `limpar`.
- O histórico só existe onde o lago fica guardado. O GitHub Actions começa do zero a cada vez, então lá ele serve de teste.
