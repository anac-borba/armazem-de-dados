"""Cumpre os prazos dos contratos e os pedidos de exclusão."""

from __future__ import annotations

import argparse
import re
from datetime import UTC, datetime
from pathlib import Path

import duckdb

from armazem.carregar import BANCO
from armazem.contratos import ler


def _existe(db: duckdb.DuckDBPyConnection, destino: str) -> bool:
    esquema, nome = destino.split(".")
    return bool(db.execute("SELECT 1 FROM information_schema.tables WHERE table_schema = ? AND table_name = ?", [esquema, nome]).fetchone())


def vencer(banco: Path = BANCO, hoje: datetime | None = None) -> dict[str, int]:
    hoje, apagadas = hoje or datetime.now(UTC), {}
    with duckdb.connect(str(banco)) as db:
        for t in ler()[1]:
            meses = re.fullmatch(r"(\d+) meses", t.guarda)
            if not meses or not _existe(db, t.destino):
                continue
            n = db.execute(f"DELETE FROM {t.destino} WHERE _extraido_em < ? - to_months(?)", [hoje, int(meses[1])]).fetchone()[0]
            n += db.execute("DELETE FROM bronze.quarentena WHERE fonte = ? AND tabela = ? AND _extraido_em < ? - to_months(?)", [t.fonte, t.nome, hoje, int(meses[1])]).fetchone()[0]
            if n:
                apagadas[t.destino] = n
    return apagadas


def esquecer(marca: str, banco: Path = BANCO) -> dict[str, int]:
    apagadas = {}
    with duckdb.connect(str(banco)) as db:
        for t in ler()[1]:
            for campo, d in t.campos.items():
                if d.get("sensibilidade") != "pseudônimo" or not _existe(db, t.destino):
                    continue
                n = db.execute(f"DELETE FROM {t.destino} WHERE {campo} = ?", [marca]).fetchone()[0]
                n += db.execute("DELETE FROM bronze.quarentena WHERE fonte = ? AND tabela = ? AND linha ->> ? = ?", [t.fonte, t.nome, campo, marca]).fetchone()[0]
                if n:
                    apagadas[f"{t.destino}.{campo}"] = n
    return apagadas


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--esquecer", metavar="MARCA")
    a = p.parse_args()
    for onde, n in (esquecer(a.esquecer) if a.esquecer else vencer()).items():
        print(f"{onde}: {n} linhas apagadas")
