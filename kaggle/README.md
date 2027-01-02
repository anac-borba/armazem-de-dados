# Brazil telecom complaints, 2015 to 2026 (Anatel)

Every complaint, report and request filed with Anatel, the Brazilian telecom regulator, about mobile, internet, landline and pay TV companies. 17 million rows that add up to 30 million records, from January 2015 on, cleaned and in a single file. There is no data about who complained.

## What was cleaned

- **Five repeated months.** Anatel publishes two files, and January to May 2020 are in both. Adding them up counts 1.27 million records twice. Here the newer file wins.
- **Subjects that changed names.** The list of subjects changed several times and reached 89 names. `tema` groups them into 14 that hold for the whole period. The original `assunto` and `problema` are kept.
- **Broken letters.** Names such as `TELECOMUNICA€åES` were fixed.
- **Merged brands.** NET counts as Claro in every year, as Anatel itself does since 2020. Other acquisitions were not merged. Nio appears in 2025, when Oi's fixed internet changed owner and name.
- **Cities.** The code is the IBGE one, with the most recent name. `populacao` is the latest IBGE estimate, the same for every year.

## Columns

| Column | Meaning |
| --- | --- |
| `mes` | First day of the month |
| `uf`, `municipio_codigo`, `municipio`, `populacao` | State, IBGE city code, city name and population. Empty when not informed |
| `empresa` | Company |
| `servico` | Mobile (prepaid or postpaid), fixed internet, landline, pay TV or other |
| `tema`, `assunto`, `problema` | Theme (mine), subject and problem (Anatel's) |
| `canal` | How the person reached Anatel |
| `condicao` | `Nova` (new), `Reaberta` (reopened) or `Reencaminhada` (forwarded) |
| `tipo` | Use `Reclamação` to count only complaints |
| `quantidade` | How many records the row adds up. Always sum this column, never count rows |

## Be careful with

- A company with more customers gets more complaints. To compare companies, use the share of `Reaberta`.
- Comparing a single `problema` only makes sense from 2020 on. For longer periods, use `tema`.
- More complaints in a city may also mean that more people know about Anatel.

## A first question

```python
import pandas as pd
d = pd.read_parquet("reclamacoes-limpas.parquet", columns=["mes", "tema", "tipo", "quantidade"])
d = d[(d.tipo == "Reclamação") & (d.tema == "Cancelamento")]
d.groupby("mes").quantidade.sum().plot()
```

## Source and code

Open data published by [Anatel](https://www.gov.br/anatel/pt-br/dados/dados-abertos). Population from [IBGE](https://www.ibge.gov.br). The code, the tests and the reason behind each correction are in the [Armazém de Dados](https://github.com/anac-borba/armazem-de-dados), and the findings are on the [dashboard](https://anac-borba.github.io/armazem-de-dados/reclamacoes/), in Portuguese.

Anatel publishes this base as open data. This is an independent project, with no link to the agency.
