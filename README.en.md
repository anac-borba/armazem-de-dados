# Data Warehouse

A data warehouse and BI site that bring together four of my projects: [Monitor de Erros](https://github.com/anac-borba/monitor-de-erros) (error tracking), [Corpora](https://github.com/anac-borba/corpora) (support knowledge base), [Cora](https://github.com/anac-borba/Cora) (personal finance) and [Render Farm](https://github.com/anac-borba/render-farm).

**[See the dashboards](https://anac-borba.github.io/armazem-de-dados/)** (in Portuguese) · [Português](README.md)

![Site health dashboard](docs/painel.jpg)

Each system answers questions about itself. The warehouse answers what none of them can answer alone, such as how many extra support questions arrive when part of a site breaks.

> [!NOTE]
> The [deliveries page](https://anac-borba.github.io/armazem-de-dados/entregas/) uses real data from GitHub and from my live sites. Everything else is simulated. My projects have little real traffic, so I run each project's real code over an invented scenario from July to December 2026. No customer or bank data is used.

- **Data contracts.** A schema change stops the load. A bad row goes to quarantine with its reason.
- **Star schema** with eleven facts and twelve dimensions. Date and module are conformed across systems.
- **Real data, daily.** Test and deployment history from my 16 repositories is pulled from the GitHub API every day and feeds a [deliveries page](https://anac-borba.github.io/armazem-de-dados/entregas/) with DORA-style metrics. It is kept apart from the simulated data.
- **From deploy to error.** Error counts from my 13 live sites come from the [error monitor](https://github.com/anac-borba/monitor-de-erros) on AWS, and each new error is linked to that site's latest deploy. It uses short-lived OIDC credentials, with no stored key, and error messages never leave AWS.
- **Security alerts.** Seven detection rules look for attacks in the access history, including ones split across many addresses, which the source system does not catch.
- **Access gate.** Each role queries a copy holding only what it may see, and every query is logged in a tamper-evident trail.
- **Slowly changing dimension (type 2)**, rebuilt from raw snapshots, so past reports never change.
- **Change data capture** on Render Farm tasks, which recovers failed attempts the source overwrites.
- **Metrics dictionary.** One definition per number, shared by the site and by the Power BI measures.
- **Data protection.** A catalogue with sensitivity and retention for every field, and a command that erases a person from every layer.

The dbt project has 144 tests, and the loader, the access gate and the real-data readers have 34. They check that no error counted by the source is lost and that incremental and full loads match row by row. With one million errors (1.8 million rows), loading takes 3.5 s and the dbt build with tests takes 9.7 s on two cores.

```bash
pip install -r requirements.txt && npm install
./montar.sh
python3 -m http.server -d _site
```

Built with DuckDB, dbt, Python and TypeScript. The reasoning behind each choice is in [`docs/decisoes`](docs/decisoes) (in Portuguese).
