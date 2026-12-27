"""Porta de entrada para consultar o armazém: cada perfil recebe só o que pode ver, e tudo fica registrado."""

from __future__ import annotations

import argparse
import hashlib
import json
import secrets
import sys
import time
from dataclasses import dataclass, field
from fnmatch import fnmatchcase
from pathlib import Path

import duckdb
import yaml

from armazem.carregar import BANCO
from armazem.contratos import RAIZ

TRILHA = RAIZ / "dados/auditoria/consultas.jsonl"
COMECO = "0" * 64


class Negada(Exception):
    pass


@dataclass(frozen=True)
class Perfil:
    nome: str
    titulo: str
    quem: str
    ve: list[str]
    menos: list[str] = field(default_factory=list)
    esconde: list[str] = field(default_factory=list)
    embaralha: list[str] = field(default_factory=list)

    def pode(self, tabela: str) -> bool:
        return any(fnmatchcase(tabela, x) for x in self.ve) and tabela not in self.menos


def perfis(arquivo: Path = RAIZ / "acesso.yml") -> dict[str, Perfil]:
    return {n: Perfil(n, **p) for n, p in yaml.safe_load(arquivo.read_text())["perfis"].items()}


def decidir(perfil: Perfil, tabelas: list[str]) -> str | None:
    fora = [t for t in tabelas if t.count(".") != 1 or not perfil.pode(t)]
    return f"o perfil {perfil.nome} não vê {', '.join(fora)}" if fora else None


def pedidas(sql: str) -> list[str]:
    with duckdb.connect() as db:
        try:
            comandos = db.extract_statements(sql)
            if len(comandos) != 1 or comandos[0].type != duckdb.StatementType.SELECT:
                raise Negada("só vale uma consulta SELECT por vez")
            return sorted(t.lower().replace('"', "") for t in db.get_table_names(sql, qualified=True))
        except duckdb.Error as e:
            raise Negada("consulta que não deu para ler") from e


def preparar(perfil: Perfil, tabelas: list[str], banco: Path) -> duckdb.DuckDBPyConnection:
    """Copia só o permitido para um banco vazio e fecha a porta. O que o perfil não vê não existe ali."""
    db = duckdb.connect()
    db.execute(f"ATTACH '{banco}' AS armazem (READ_ONLY)")
    sal = secrets.token_hex(16)
    for tabela in tabelas:
        esquema, nome = tabela.split(".")
        colunas = [c for (c,) in db.execute(
            "SELECT column_name FROM duckdb_columns() WHERE database_name = 'armazem' AND schema_name = ? AND table_name = ? ORDER BY column_index", [esquema, nome]).fetchall()]
        if not colunas:
            raise Negada(f"{tabela} não existe")
        lista = ", ".join(f"left(md5('{sal}' || {c}), 12) AS {c}" if c in perfil.embaralha else f'"{c}"' for c in colunas if c not in perfil.esconde)
        db.execute(f"CREATE SCHEMA IF NOT EXISTS {esquema}")
        db.execute(f'CREATE TABLE {esquema}."{nome}" AS SELECT {lista} FROM armazem.{esquema}."{nome}"')
    db.execute("DETACH armazem")
    db.execute("SET enable_external_access = false")
    db.execute("SET lock_configuration = true")
    return db


def marca(registro: dict) -> str:
    return hashlib.sha256(json.dumps(registro, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def registrar(registro: dict, trilha: Path = TRILHA) -> None:
    trilha.parent.mkdir(parents=True, exist_ok=True)
    antes = json.loads(trilha.read_text().splitlines()[-1])["marca"] if trilha.exists() and trilha.stat().st_size else COMECO
    registro = {**registro, "anterior": antes}
    with trilha.open("a") as f:
        f.write(json.dumps({**registro, "marca": marca(registro)}, ensure_ascii=False) + "\n")


def conferir(trilha: Path = TRILHA) -> int | None:
    """Número da primeira linha mexida, ou None se a trilha está inteira."""
    antes = COMECO
    for n, linha in enumerate(trilha.read_text().splitlines(), 1):
        registro = json.loads(linha)
        dita = registro.pop("marca", None)
        if registro.get("anterior") != antes or marca(registro) != dita:
            return n
        antes = dita
    return None


def consultar(sql: str, perfil: str, quem: str, banco: Path = BANCO, trilha: Path = TRILHA) -> tuple[list[str], list[tuple]]:
    registro = {"consulta_id": secrets.token_hex(8), "quando": int(time.time() * 1000), "quem": quem, "perfil": perfil, "tabelas": "", "resultado": "negada", "motivo": None, "linhas": 0}
    try:
        p = perfis().get(perfil)
        if not p:
            raise Negada(f"o perfil {perfil} não existe")
        tabelas = pedidas(sql)
        registro["tabelas"] = ", ".join(tabelas)
        if motivo := decidir(p, tabelas):
            raise Negada(motivo)
        with preparar(p, tabelas, banco) as db:
            try:
                r = db.execute(sql)
                nomes, linhas = [c[0] for c in r.description], r.fetchall()
            except duckdb.Error as e:
                raise Negada("a consulta pediu algo que não existe para este perfil") from e
        registro |= {"resultado": "liberada", "linhas": len(linhas)}
        return nomes, linhas
    except Negada as e:
        registro["motivo"] = str(e)
        raise
    finally:
        registrar(registro, trilha)


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("consulta", nargs="?")
    a.add_argument("--perfil", choices=list(perfis()))
    a.add_argument("--quem", help="código da pessoa, nunca o nome")
    a.add_argument("--conferir", action="store_true", help="confere se alguém mexeu na trilha")
    o = a.parse_args()
    if o.conferir:
        ruim = conferir()
        sys.exit(f"A trilha foi alterada a partir da linha {ruim}." if ruim else print("A trilha está inteira."))
    if not (o.consulta and o.perfil and o.quem):
        a.error("informe a consulta, --perfil e --quem")
    try:
        nomes, linhas = consultar(o.consulta, o.perfil, o.quem)
        print("\t".join(nomes), *("\t".join(map(str, x)) for x in linhas), sep="\n")
    except Negada as e:
        sys.exit(f"Negada: {e}.")
