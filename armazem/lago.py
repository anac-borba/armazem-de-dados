"""Guarda o modelo estrela em Iceberg, com o histórico de cada tabela, para outras ferramentas lerem sem passar pelo DuckDB."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import UTC, date, datetime, timedelta
from functools import reduce
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.compute as pc
from pyiceberg.catalog.sql import SqlCatalog
from pyiceberg.exceptions import NoSuchTableError
from pyiceberg.expressions import And, BooleanExpression, EqualTo, GreaterThanOrEqual, LessThan, Or
from pyiceberg.table import ALWAYS_TRUE, Table
from pyiceberg.transforms import MonthTransform

from armazem.carregar import BANCO
from armazem.contratos import RAIZ

LAGO = RAIZ / "dados/lago"
ESQUEMA = "ouro"
IMPRESSOES = "armazem.impressoes"
GUARDAR = timedelta(days=90)


def abrir(lago: Path = LAGO) -> SqlCatalog:
    lago.mkdir(parents=True, exist_ok=True)
    catalogo = SqlCatalog("armazem", uri=f"sqlite:///{lago / 'catalogo.db'}", warehouse=f"file://{lago.resolve()}")
    catalogo.create_namespace_if_not_exists(ESQUEMA)
    return catalogo


def _impressao(t: pa.Table) -> str:
    soma = hashlib.sha256()
    for linha in t.to_batches():
        for coluna in linha.columns:
            soma.update(repr(coluna.to_pylist()).encode())
    return soma.hexdigest()[:16]


def _meses(t: pa.Table, dia: str) -> list[date]:
    return sorted({d.replace(day=1) for d in pc.unique(t[dia]).to_pylist() if d})


def _seguinte(mes: date) -> date:
    return (mes + timedelta(days=32)).replace(day=1)


def _do_mes(dia: str, mes: str) -> BooleanExpression:
    return And(GreaterThanOrEqual(dia, mes), LessThan(dia, _seguinte(date.fromisoformat(mes)).isoformat()))


def _partes(t: pa.Table, dia: str | None) -> dict[str, pa.Table]:
    if not dia:
        return {"tudo": t}
    return {str(m): t.filter(pc.and_(pc.greater_equal(t[dia], m), pc.less(t[dia], _seguinte(m)))) for m in _meses(t, dia)}


def _ler(db: duckdb.DuckDBPyConnection, tabela: str) -> tuple[pa.Table, str | None]:
    colunas = db.execute("SELECT column_name, data_type FROM information_schema.columns WHERE table_schema = ? AND table_name = ? ORDER BY ordinal_position", [ESQUEMA, tabela]).fetchall()
    dia = next((c for c, tipo in colunas if tipo == "DATE"), None) if tabela.startswith("fato_") else None
    if dia and db.execute(f"SELECT count(*) FROM {ESQUEMA}.{tabela} WHERE {dia} IS NULL").fetchone()[0]:
        dia = None
    leitor = db.cursor()
    leitor.sql("SET TimeZone = 'UTC'")
    return leitor.sql(f"SELECT * FROM {ESQUEMA}.{tabela} ORDER BY ALL").to_arrow_table(), dia


def publicar(banco: Path = BANCO, lago: Path = LAGO) -> dict[str, list[str]]:
    """Regrava só o mês que mudou. Uma tabela igual à da última vez não ganha versão nova."""
    catalogo, mexidas = abrir(lago), {}
    with duckdb.connect(str(banco), read_only=True) as db:
        db.execute("SET TimeZone = 'UTC'")
        nomes = [n for (n,) in db.execute("SELECT table_name FROM information_schema.tables WHERE table_schema = ? ORDER BY 1", [ESQUEMA]).fetchall()]
        for nome in nomes:
            dados, dia = _ler(db, nome)
            try:
                tabela = catalogo.load_table((ESQUEMA, nome))
            except NoSuchTableError:
                tabela = catalogo.create_table((ESQUEMA, nome), schema=dados.schema)
                if dia:
                    with tabela.update_spec() as s:
                        s.add_field(dia, MonthTransform(), "mes")
            with tabela.update_schema(allow_incompatible_changes=True) as s:
                s.union_by_name(dados.schema)
                for sobra in set(tabela.schema().column_names) - set(dados.column_names):
                    s.delete_column(sobra)
            partes = _partes(dados, dia)
            agora = {k: _impressao(v) for k, v in partes.items()}
            antes = json.loads(tabela.properties.get(IMPRESSOES, "{}"))
            mudou = [k for k in {**antes, **agora} if antes.get(k) != agora.get(k)]
            if not mudou:
                continue
            novas = pa.concat_tables([dados.slice(0, 0), *(partes[k] for k in mudou if k in partes)])
            with tabela.transaction() as t:
                if not tabela.current_snapshot():
                    t.append(novas)
                else:
                    t.overwrite(novas, overwrite_filter=ALWAYS_TRUE if not antes or "tudo" in mudou else reduce(Or, [_do_mes(dia, k) for k in mudou]))
                t.set_properties({IMPRESSOES: json.dumps(agora)})
            mexidas[nome] = sorted(mudou)
    return mexidas


def _versao(tabela: Table, em: datetime | None) -> int | None:
    if em is None:
        atual = tabela.current_snapshot()
        return atual.snapshot_id if atual else None
    v = tabela.snapshot_as_of_timestamp(int(em.timestamp() * 1000))
    if v is None:
        raise LookupError(f"{tabela.name()[-1]} ainda não existia em {em:%d/%m/%Y %H:%M}")
    return v.snapshot_id


def consultar(sql: str, em: datetime | None = None, lago: Path = LAGO) -> list[tuple]:
    """Responde como o armazém estava num instante. As tabelas da consulta não levam o nome do esquema."""
    catalogo = abrir(lago)
    with duckdb.connect() as db:
        db.execute("SET TimeZone = 'UTC'")
        for _, nome in catalogo.list_tables(ESQUEMA):
            if nome in sql:
                tabela = catalogo.load_table((ESQUEMA, nome))
                db.register(nome, tabela.scan(snapshot_id=_versao(tabela, em)).to_arrow())
        return db.execute(sql).fetchall()


def historico(nome: str, lago: Path = LAGO) -> list[tuple[datetime, int]]:
    """As versões guardadas e quantas linhas cada uma tinha. Uma publicação que mexeu em vários meses conta uma vez."""
    tabela = abrir(lago).load_table((ESQUEMA, nome))
    por_instante = {}
    for v in tabela.metadata.snapshots:
        por_instante[v.timestamp_ms // 1000] = int(v.summary["total-records"]) if v.summary else 0
    return [(datetime.fromtimestamp(s, UTC), n) for s, n in sorted(por_instante.items())]


def _varrer(tabela: Table) -> int:
    """Apaga do disco o que nenhuma versão viva usa mais."""
    pasta = Path(tabela.location().removeprefix("file://"))
    vivos = {tabela.metadata_location, *(m.metadata_file for m in tabela.metadata.metadata_log), *(v.manifest_list for v in tabela.metadata.snapshots)}
    for v in tabela.metadata.snapshots:
        for m in v.manifests(tabela.io):
            vivos.add(m.manifest_path)
            vivos.update(e.data_file.file_path for e in m.fetch_manifest_entry(tabela.io, discard_deleted=True))
    caminhos = {Path(str(v).removeprefix("file://")).resolve() for v in vivos}
    mortos = [a for a in pasta.rglob("*") if a.is_file() and a.resolve() not in caminhos]
    for a in mortos:
        a.unlink()
    return len(mortos)


def limpar(lago: Path = LAGO, antes_de: datetime | None = None) -> int:
    catalogo, corte, apagados = abrir(lago), antes_de or datetime.now(UTC) - GUARDAR, 0
    for quem in catalogo.list_tables(ESQUEMA):
        tabela = catalogo.load_table(quem)
        atual = tabela.current_snapshot()
        velhas = [v.snapshot_id for v in tabela.metadata.snapshots if v.timestamp_ms < corte.timestamp() * 1000 and v != atual]
        if velhas:
            tabela.maintenance.expire_snapshots().by_ids(velhas).commit()
            tabela.refresh()
        apagados += _varrer(tabela)
    return apagados


def esquecer(marca: str, lago: Path = LAGO) -> dict[str, int]:
    """Tira a pessoa da versão atual e joga fora as antigas dessas tabelas, porque nelas a pessoa ainda estaria."""
    catalogo, tiradas = abrir(lago), {}
    for quem in catalogo.list_tables(ESQUEMA):
        tabela = catalogo.load_table(quem)
        campo = next((c for c in tabela.schema().column_names if c == "pessoa"), None)
        if not campo:
            continue
        n = tabela.scan(row_filter=EqualTo(campo, marca)).to_arrow().num_rows
        if n:
            tabela.delete(EqualTo(campo, marca))
        atual = tabela.current_snapshot()
        velhas = [v.snapshot_id for v in tabela.metadata.snapshots if v != atual]
        if velhas:
            tabela.maintenance.expire_snapshots().by_ids(velhas).commit()
        tabela.refresh()
        _varrer(tabela)
        tiradas[quem[-1]] = n
    return tiradas


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    c = p.add_subparsers(dest="comando", required=True)
    c.add_parser("publicar")
    c.add_parser("limpar", help="joga fora versões com mais de 90 dias")
    c.add_parser("historico").add_argument("tabela")
    c.add_parser("esquecer").add_argument("marca")
    ver = c.add_parser("consultar")
    ver.add_argument("sql")
    ver.add_argument("--em", type=lambda t: datetime.fromisoformat(t).astimezone(UTC), help="instante, como 2026-12-30T18:00")
    a = p.parse_args()
    try:
        if a.comando == "publicar":
            for nome, partes in publicar().items():
                print(f"{nome:22} {', '.join(partes) if len(partes) < 6 else f'{len(partes)} meses'}")
        elif a.comando == "limpar":
            print(f"{limpar()} arquivos apagados")
        elif a.comando == "historico":
            for quando, linhas in historico(a.tabela):
                print(f"{quando:%d/%m/%Y %H:%M:%S}  {linhas} linhas")
        elif a.comando == "esquecer":
            for nome, n in esquecer(a.marca).items():
                print(f"{nome}: {n} linhas tiradas, e o histórico foi junto")
        else:
            for linha in consultar(a.sql, a.em):
                print(*linha, sep="\t")
    except LookupError as e:
        sys.exit(str(e))
