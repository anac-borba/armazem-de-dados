"""Leva os arquivos da chegada para a camada bronze, seguindo os contratos."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import duckdb

from armazem.contratos import RAIZ, Tabela, ler

BANCO = RAIZ / "dados/armazem.duckdb"
CONTROLE = ["_extraido_em", "_lote"]


class ContratoQuebrado(Exception):
    pass


def conferir_formato(tabela: Tabela, arquivos: list[Path]) -> None:
    esperado = set(tabela.campos) | set(CONTROLE)
    for arquivo in arquivos:
        with arquivo.open() as f:
            primeira = f.readline()
        if not primeira.strip():
            continue
        veio = set(json.loads(primeira))
        if veio != esperado:
            novos, faltam = sorted(veio - esperado), sorted(esperado - veio)
            raise ContratoQuebrado(f"{tabela.fonte}.{tabela.nome}: campos fora do contrato {novos}, campos que faltam {faltam} ({arquivo.name})")


def motivo(tabela: Tabela) -> str:
    partes = [f"CASE WHEN {c} IS NULL THEN 'sem {c}' END" for c, d in tabela.campos.items() if d.get("obrigatorio")]
    partes += [f"CASE WHEN NOT coalesce({sql}, true) THEN '{nome}' END" for nome, sql in tabela.regras.items()]
    return f"nullif(concat_ws(', ', {', '.join(partes)}), '')" if partes else "NULL"


def carregar_tabela(db: duckdb.DuckDBPyConnection, tabela: Tabela, chegada: Path) -> tuple[int, int, int]:
    arquivos = sorted((chegada / tabela.fonte / tabela.nome).glob("*.jsonl"))
    campos = list(tabela.campos)
    colunas = {**{c: d["tipo"] for c, d in tabela.campos.items()}, "_extraido_em": "TIMESTAMPTZ", "_lote": "VARCHAR"}
    db.execute(f"CREATE TABLE IF NOT EXISTS {tabela.destino} ({', '.join(f'{c} {t}' for c, t in colunas.items())}, _carregado_em TIMESTAMPTZ)")
    if not arquivos:
        return 0, 0, 0
    conferir_formato(tabela, arquivos)
    tipos = ", ".join(f"{c}: '{t}'" for c, t in colunas.items())
    db.execute(
        f"""CREATE OR REPLACE TEMP TABLE novas AS
        SELECT * EXCLUDE (vez), {motivo(tabela)} AS _motivo FROM (
          SELECT *, row_number() OVER (PARTITION BY {', '.join([*campos, '_extraido_em'])}) AS vez
          FROM read_json($arquivos, format = 'newline_delimited', columns = {{{tipos}}})
          WHERE _lote NOT IN (SELECT lote FROM bronze._lotes WHERE fonte = $fonte AND tabela = $tabela))""",
        {"arquivos": [str(a) for a in arquivos], "fonte": tabela.fonte, "tabela": tabela.nome},
    )
    db.execute("BEGIN")
    db.execute(f"INSERT INTO {tabela.destino} SELECT * EXCLUDE (_motivo), now() FROM novas WHERE _motivo IS NULL")
    db.execute(
        "INSERT INTO bronze.quarentena SELECT ?, ?, _motivo, to_json(novas), _extraido_em, _lote, now() FROM novas WHERE _motivo IS NOT NULL",
        [tabela.fonte, tabela.nome],
    )
    db.execute(
        "INSERT INTO bronze._lotes SELECT ?, ?, _lote, count(*), count(_motivo), now() FROM novas GROUP BY _lote",
        [tabela.fonte, tabela.nome],
    )
    db.execute("COMMIT")
    total, ruins, lotes = db.execute("SELECT count(*), count(_motivo), count(DISTINCT _lote) FROM novas").fetchone()
    return total - ruins, ruins, lotes


def carregar(banco: Path = BANCO, chegada: Path = RAIZ / "dados/chegada", so: set[str] | None = None) -> dict[str, tuple[int, int, int]]:
    banco.parent.mkdir(parents=True, exist_ok=True)
    _, tabelas = ler()
    with duckdb.connect(str(banco)) as db:
        db.execute("SET TimeZone = 'UTC'")
        db.execute("CREATE SCHEMA IF NOT EXISTS bronze")
        db.execute("CREATE TABLE IF NOT EXISTS bronze._lotes (fonte VARCHAR, tabela VARCHAR, lote VARCHAR, linhas BIGINT, recusadas BIGINT, carregado_em TIMESTAMPTZ)")
        db.execute("CREATE TABLE IF NOT EXISTS bronze.quarentena (fonte VARCHAR, tabela VARCHAR, motivo VARCHAR, linha JSON, _extraido_em TIMESTAMPTZ, _lote VARCHAR, _carregado_em TIMESTAMPTZ)")
        return {f"{t.fonte}.{t.nome}": carregar_tabela(db, t, chegada) for t in tabelas if t.banco == "armazem" and (so is None or t.destino.split(".")[1] in so)}


if __name__ == "__main__":
    try:
        for nome, (boas, ruins, lotes) in carregar().items():
            print(f"{nome:28} {boas:>8} linhas  {ruins:>4} em quarentena  {lotes:>5} lotes novos")
    except ContratoQuebrado as e:
        sys.exit(f"Carga interrompida. {e}")
