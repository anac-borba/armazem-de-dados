"""Leva o modelo estrela para o BigQuery e confere se cada métrica dá o mesmo número que aqui.

Uso, no Cloud Shell do Google ou onde você tiver entrado com o gcloud:
    python -m nuvem.bigquery --projeto SEU-PROJETO

Funciona no modo gratuito, sem cartão. Nele as tabelas somem em 60 dias, e uma tabela dividida por data perderia na hora
tudo o que for mais velho que isso. Por isso a divisão por mês só entra com --dividir, para contas com cobrança.
"""

from __future__ import annotations

import argparse
import re
import sys
import tempfile
from datetime import date
from pathlib import Path

import duckdb
import sqlglot
import yaml
from google.cloud import bigquery

from armazem.contratos import RAIZ

BANCO = RAIZ / "dados/armazem.duckdb"
TIPOS = {"BIGINT": "INT64", "INTEGER": "INT64", "DOUBLE": "FLOAT64", "DATE": "DATE", "BOOLEAN": "BOOL"}


def tipo(sql: str) -> str:
    return "NUMERIC" if sql.startswith("DECIMAL") else "TIMESTAMP" if sql.startswith("TIMESTAMP") else TIPOS.get(sql, "STRING")


def modelos() -> list[dict]:
    return yaml.safe_load((RAIZ / "transformacao/models/ouro/ouro.yml").read_text())["models"]


def metricas() -> dict[str, dict]:
    """As que são um retrato num dia precisam da data de corte, e ficam para o painel."""
    return {n: m for n, m in yaml.safe_load((RAIZ / "painel/metricas.yml").read_text()).items() if not m.get("retrato")}


def por_mes(m: dict) -> str:
    onde = f" AND ({m['onde']})" if m.get("onde") else ""
    return f"SELECT date_trunc('month', {m['dia']})::DATE AS mes, {m['sql']} AS valor FROM ouro.{m['tabela']} WHERE {m['dia']} IS NOT NULL{onde} GROUP BY 1 ORDER BY 1"


def traduzir(m: dict, conjunto: str) -> str:
    """O BigQuery não tem mediana entre as funções de agregação, então ela sai de uma lista com os valores do mês."""
    if achada := re.fullmatch(r"median\((\w+)\)(.*)", m["sql"]):
        coluna, resto = achada.groups()
        lista = para_bigquery(por_mes({**m, "sql": "array_agg(1)"}), conjunto).replace("ARRAY_AGG(1)", f"ARRAY_AGG({coluna} IGNORE NULLS ORDER BY {coluna})")
        return f"SELECT mes, (SELECT AVG(x) FROM UNNEST(valor) AS x WITH OFFSET AS i WHERE i IN (DIV(ARRAY_LENGTH(valor) - 1, 2), DIV(ARRAY_LENGTH(valor), 2))){resto} AS valor FROM ({lista.rsplit(' ORDER BY', 1)[0]}) AS meses"
    return para_bigquery(por_mes(m), conjunto)


def para_bigquery(sql: str, conjunto: str) -> str:
    arvore = sqlglot.parse_one(sql, read="duckdb")
    for t in arvore.find_all(sqlglot.exp.Table):
        if t.db == "ouro":
            t.set("db", sqlglot.to_identifier(conjunto))
    return arvore.sql(dialect="bigquery").replace("TIMESTAMP_TRUNC(", "DATE_TRUNC(")


def configurar(m: dict, dividir: bool) -> bigquery.LoadJobConfig:
    campos = [bigquery.SchemaField(c["name"], tipo(c["data_type"]), description=c["description"]) for c in m["columns"]]
    nomes, c = [x["name"] for x in m["columns"]], bigquery.LoadJobConfig(schema=campos, source_format=bigquery.SourceFormat.PARQUET, write_disposition="WRITE_TRUNCATE")
    if m["name"].startswith("fato_") and "data_id" in nomes:
        c.clustering_fields = ["data_id", *[n for n in nomes if n.endswith("_id") and n != "data_id"][1:3]]
        if dividir:
            c.time_partitioning = bigquery.TimePartitioning(type_="MONTH", field="data_id")
    return c


def carregar(cliente: bigquery.Client, conjunto: str, dividir: bool, banco: Path = BANCO) -> int:
    alvo, total = f"{cliente.project}.{conjunto}", 0
    novo = bigquery.Dataset(alvo)
    novo.location = "US"
    cliente.create_dataset(novo, exists_ok=True)
    with tempfile.TemporaryDirectory() as pasta, duckdb.connect(str(banco), read_only=True) as db:
        for m in modelos():
            arquivo = Path(pasta) / f"{m['name']}.parquet"
            db.execute(f"COPY ouro.{m['name']} TO '{arquivo}' (FORMAT parquet)")
            with arquivo.open("rb") as f:
                cliente.load_table_from_file(f, f"{alvo}.{m['name']}", job_config=configurar(m, dividir)).result()
            aqui = db.execute(f"SELECT count(*) FROM ouro.{m['name']}").fetchone()[0]
            la = cliente.get_table(f"{alvo}.{m['name']}").num_rows
            if la != aqui:
                raise SystemExit(f"{m['name']}: {aqui} linhas aqui e {la} no BigQuery")
            total += aqui
    for nome, m in metricas().items():
        visao = bigquery.Table(f"{alvo}.metrica_{nome}")
        visao.view_query, visao.description = traduzir(m, conjunto), m["definicao"]
        cliente.delete_table(visao, not_found_ok=True)
        cliente.create_table(visao)
    return total


def conferir(cliente: bigquery.Client, conjunto: str, banco: Path = BANCO) -> list[str]:
    diferentes = []
    with duckdb.connect(str(banco), read_only=True) as db:
        for nome, m in metricas().items():
            aqui = {str(a): float(b) for a, b in db.execute(por_mes(m)).fetchall() if b is not None}
            la = {(a.isoformat() if isinstance(a, date) else str(a)): float(b) for a, b in cliente.query(f"SELECT mes, valor FROM `{cliente.project}.{conjunto}.metrica_{nome}`").result() if b is not None}
            for mes in sorted(aqui.keys() | la.keys()):
                x, y = aqui.get(mes), la.get(mes)
                if x is None or y is None or abs(x - y) > 1e-6 * max(1, abs(x)):
                    diferentes.append(f"{m['nome']} em {mes}: {x} aqui, {y} no BigQuery")
    return diferentes


def principal() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--projeto", required=True)
    p.add_argument("--conjunto", default="armazem")
    p.add_argument("--dividir", action="store_true", help="divide os fatos por mês; só com cobrança ligada")
    a = p.parse_args()
    cliente = bigquery.Client(project=a.projeto)
    print(f"{carregar(cliente, a.conjunto, a.dividir):,} linhas em {len(modelos())} tabelas e {len(metricas())} visões".replace(",", "."))
    diferentes = conferir(cliente, a.conjunto)
    if diferentes:
        print(*diferentes, sep="\n")
        sys.exit(f"{len(diferentes)} números diferentes")
    print("Todas as métricas, mês a mês, deram o mesmo número.")


if __name__ == "__main__":
    principal()
