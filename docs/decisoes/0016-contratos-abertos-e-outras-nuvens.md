# 16. Contratos abertos, BigQuery e Power BI gerado

**Situação:** aceita em dezembro de 2026

## Contexto

O armazém só servia a si mesmo. Os contratos usavam um formato meu, o modelo só rodava no DuckDB, e no Power BI era preciso montar tudo à mão.

## Decisão

- **Contratos no padrão ODCS.** O formato daqui continua sendo a fonte. A cada montagem, ele é convertido para o [Open Data Contract Standard](https://bitol-io.github.io/open-data-contract-standard/), que outras ferramentas leem, e o resultado é conferido pelo esquema oficial.
- **BigQuery pela mesma definição.** As tabelas sobem como estão, e as métricas viram visões, traduzidas do mesmo dicionário. Depois da carga, um comando compara cada métrica, mês a mês, com o DuckDB.
- **Power BI escrito por código.** O projeto (`.pbip`) sai com tabelas, ligações, medidas e uma página por painel. A biblioteca da Microsoft abre o modelo no CI e confere as ligações e as medidas.

## Alternativas consideradas

- **Trocar o meu formato pelo ODCS:** ele é mais verboso, e as regras de quarentena teriam que ir em campos personalizados.
- **Reescrever os modelos do dbt para o BigQuery:** dobraria o que manter. Levar o resultado pronto basta para consultar de lá.

## Consequências

- O BigQuery foi testado num emulador, não na nuvem. O gratuito apaga as tabelas em 60 dias.
- O BigQuery não tem mediana entre as funções de agregação, então ela é calculada a partir da lista de valores.
- A biblioteca da Microsoft garante que o modelo abre. As telas só dá para ver no Power BI Desktop, no Windows.
