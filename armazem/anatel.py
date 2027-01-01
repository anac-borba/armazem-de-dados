"""Carrega a base da Anatel num banco só dela: 24 milhões de linhas, conferidas pelo mesmo contrato."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import duckdb

from armazem.carregar import ContratoQuebrado, motivo
from armazem.contratos import RAIZ, Tabela, ler
from fontes.anatel import CHEGADA

BANCO = RAIZ / "dados/anatel.duckdb"
ALVO = RAIZ / "transformacao/target-anatel"


def contrato() -> Tabela:
    return next(t for t in ler()[1] if t.fonte == "anatel")


def carregar(banco: Path = BANCO, chegada: Path = CHEGADA, onde: str = "true") -> tuple[int, int]:
    t = contrato()
    campos = t.campos
    banco.unlink(missing_ok=True)
    with duckdb.connect(str(banco)) as db:
        db.execute("SET TimeZone = 'UTC'; SET preserve_insertion_order = false; CREATE SCHEMA bronze")
        db.execute(f"CREATE VIEW veio AS SELECT *, parse_filename(filename, true) AS _arquivo FROM read_parquet('{chegada}/*.parquet', filename = true) WHERE {onde}")
        veio = {c for (c,) in db.execute("SELECT column_name FROM (DESCRIBE veio)").fetchall()} - {"filename", "_arquivo"}
        if veio != set(campos):
            raise ContratoQuebrado(f"{t.fonte}.{t.nome}: campos fora do contrato {sorted(veio - set(campos))}, campos que faltam {sorted(set(campos) - veio)}")
        certo = ", ".join(f"try_cast(nullif(trim({c}), '') AS {d['tipo']}) AS {c}" for c, d in campos.items())
        db.execute(f"CREATE VIEW certo AS SELECT *, {motivo(t)} AS _motivo FROM (SELECT {certo}, _arquivo FROM veio)")
        db.execute(f"CREATE TABLE {t.destino} AS SELECT * EXCLUDE (_motivo) FROM certo WHERE _motivo IS NULL")
        db.execute("CREATE TABLE bronze.anatel_quarentena AS SELECT * FROM certo WHERE _motivo IS NOT NULL")
        db.execute("DROP VIEW certo; DROP VIEW veio")
        db.execute("CREATE TABLE bronze.ibge_populacao (municipio VARCHAR, ano INTEGER, pessoas INTEGER)")
        if (chegada / "populacao.csv").exists():
            db.execute(f"INSERT INTO bronze.ibge_populacao SELECT * FROM read_csv('{chegada}/populacao.csv', header = true, columns = {{municipio: 'VARCHAR', ano: 'INTEGER', pessoas: 'INTEGER'}})")
        return tuple(db.execute(f"SELECT (SELECT count(*) FROM {t.destino}), (SELECT count(*) FROM bronze.anatel_quarentena)").fetchone())


def montar(banco: Path = BANCO, alvo: Path = ALVO, projeto: Path = RAIZ / "transformacao") -> int:
    env = {**os.environ, "ARMAZEM": str(banco), "ANATEL": "sim", "DBT_PROFILES_DIR": "."}
    return subprocess.run(["dbt", "--quiet", "build", "--select", "tag:anatel", "--target-path", str(alvo)], cwd=projeto, env=env).returncode


if __name__ == "__main__":
    try:
        boas, ruins = carregar()
    except ContratoQuebrado as e:
        sys.exit(f"Carga interrompida. {e}")
    print(f"{'anatel.reclamacoes':28} {boas:>8} linhas  {ruins:>4} em quarentena")
    sys.exit(montar())
