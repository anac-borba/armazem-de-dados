# Data Warehouse

A data warehouse and BI site in two parts: four of my projects ([error tracking](https://github.com/anac-borba/monitor-de-erros), [support knowledge base](https://github.com/anac-borba/corpora), [personal finance](https://github.com/anac-borba/Cora) and [render farm](https://github.com/anac-borba/render-farm)) in one model, and a public base of **24 million telecom complaints** from Anatel, the Brazilian regulator.

**[See the dashboards](https://anac-borba.github.io/armazem-de-dados/)** (in Portuguese) · [Português](README.md)

![Telecom complaints dashboard](docs/painel.jpg)

## Three results

- **What the data showed.** Complaints from people who cannot cancel a telecom service grew 29% in a year, while all complaints grew 7% ([dashboard, in Portuguese](https://anac-borba.github.io/armazem-de-dados/reclamacoes/)).
- **What almost went wrong.** Five months of 2020 appear in both files the agency publishes. Adding them up would count 1.27 million records twice, with no error on screen.
- **How far to trust it.** I planted known errors in 990,000 real rows. Common checks found 33% of them, and checks that learn from earlier years found 81% ([method, in Portuguese](docs/decisoes/0018-plantar-erros-em-dado-real.md)).

> [!NOTE]
> The [complaints](https://anac-borba.github.io/armazem-de-dados/reclamacoes/) and [deliveries](https://anac-borba.github.io/armazem-de-dados/entregas/) pages use real data. Everything else is simulated: it runs the real code of four of my projects over an invented scenario. No customer or bank data is used.

## What is inside

- **24 million real rows.** The public complaints base is loaded, modelled and tested in 41 seconds on two cores. A monthly job keeps its own verified Parquet copy.
- **Data contracts.** A schema change stops the load. A bad row goes to quarantine with its reason.
- **Star schema** with eleven facts and twelve dimensions. Date and module are conformed across systems.
- **Real data, daily.** Test and deployment history from my 16 repositories is pulled from the GitHub API every day and feeds a [deliveries page](https://anac-borba.github.io/armazem-de-dados/entregas/) with DORA-style metrics. It is kept apart from the simulated data.
- **From deploy to error.** Error counts from my 13 live sites come from the [error monitor](https://github.com/anac-borba/monitor-de-erros) on AWS, and each new error is linked to that site's latest deploy. It uses short-lived OIDC credentials, with no stored key, and error messages never leave AWS.
- **Security alerts.** Seven detection rules look for attacks in the access history, including ones split across many addresses, which the source system does not catch.
- **Access gate.** Each role queries a copy holding only what it may see, and every query is logged in a tamper-evident trail.
- **Slowly changing dimension (type 2)**, rebuilt from raw snapshots, so past reports never change.
- **Change data capture** on Render Farm tasks, which recovers failed attempts the source overwrites.
- **Metrics dictionary.** One definition per number, shared by the site and by the Power BI measures.
- **Browser SQL.** The [query page](https://anac-borba.github.io/armazem-de-dados/consultar/) runs DuckDB in the browser over the star schema.
- **Streaming.** A bridge publishes change events from my [distributed database](https://github.com/anac-borba/kv-raft) to Kafka in transactions, and the warehouse stores rows and offsets together, so either side can crash without losing or repeating a change.
- **Open contracts, BigQuery and Power BI.** Contracts are exported to the ODCS standard, the model loads into BigQuery with every metric compared month by month, and the Power BI project (`.pbip`) is generated from code.
- **Measured.** With sorted files, a query over 20 million rows opens 2 blocks instead of 163. Up to 50 million rows on one machine, DuckDB was 4 to 16 times faster than Spark ([numbers, in Portuguese](docs/desempenho.md)).
- **Data protection.** A catalogue with sensitivity and retention for every field, and a command that erases a person from every layer.

The dbt project has 198 tests, and the Python code has 88. They check, among other things, that no record from the source is lost and that incremental and full loads match row by row.

## Run

```bash
pip install -r requirements.txt && npm install
./montar.sh
python3 -m http.server -d _site
```

Built with DuckDB, dbt, Python and TypeScript. The reasoning behind each choice is in [`docs/decisoes`](docs/decisoes) (in Portuguese).
