"""Acompanha o KV Raft e mantém o estado de cada tarefa do Render Farm atualizado em menos de um segundo."""

from __future__ import annotations

import argparse
import itertools
import json
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import duckdb

from armazem.carregar import BANCO, motivo
from armazem.contratos import RAIZ, Tabela, ler

VIVO = RAIZ / "dados/ao_vivo.duckdb"
TABELA = next(t for t in ler()[1] if (t.fonte, t.nome) == ("render", "mudancas_tarefas"))
ESPERA = 25


def abrir(banco: Path = VIVO) -> duckdb.DuckDBPyConnection:
    banco.parent.mkdir(parents=True, exist_ok=True)
    db = duckdb.connect(str(banco))
    db.execute("SET TimeZone = 'UTC'")
    db.execute("CREATE TABLE IF NOT EXISTS posicoes (grupo INTEGER PRIMARY KEY, indice UBIGINT NOT NULL)")
    db.execute("CREATE TABLE IF NOT EXISTS mudancas (grupo INTEGER, indice UBIGINT, epoca UBIGINT, op VARCHAR, chave VARCHAR, valor VARCHAR, lida_em TIMESTAMPTZ, PRIMARY KEY (grupo, indice, chave))")
    db.execute("CREATE TABLE IF NOT EXISTS quarentena (grupo INTEGER, indice UBIGINT, chave VARCHAR, valor VARCHAR, motivo VARCHAR, lida_em TIMESTAMPTZ)")
    colunas = ", ".join(f"{c} {d['tipo']}" for c, d in TABELA.campos.items())
    db.execute(f"CREATE TABLE IF NOT EXISTS atual (chave VARCHAR PRIMARY KEY, grupo INTEGER, epoca UBIGINT, indice UBIGINT, vive BOOLEAN, enviada_em TIMESTAMPTZ, lida_em TIMESTAMPTZ, {colunas})")
    db.execute("CREATE OR REPLACE VIEW tarefas AS SELECT * EXCLUDE (grupo, epoca, indice, vive) FROM atual WHERE vive")
    return db


def posicao(db: duckdb.DuckDBPyConnection, grupo: int) -> int:
    r = db.execute("SELECT indice FROM posicoes WHERE grupo = ?", [grupo]).fetchone()
    return r[0] if r else 0


def guardar(db: duckdb.DuckDBPyConnection, grupo: int, mudancas: list[dict], ate: int, tabela: Tabela = TABELA) -> int:
    """As mudanças e a posição entram na mesma transação: cair no meio não perde nem repete nada."""
    campos, tipos = list(tabela.campos), {c: d["tipo"] for c, d in tabela.campos.items()}
    db.execute("BEGIN")
    try:
        db.execute("CREATE OR REPLACE TEMP TABLE chegou (indice UBIGINT, epoca UBIGINT, op VARCHAR, chave VARCHAR, valor VARCHAR)")
        linhas = [(m["indice"], m.get("epoca", 0), m["op"], m["chave"], m["valor"] if isinstance(m.get("valor"), str) else None) for m in mudancas]
        if linhas:
            db.executemany("INSERT INTO chegou VALUES (?, ?, ?, ?, ?)", linhas)
        db.execute("INSERT INTO mudancas SELECT ?, indice, epoca, op, chave, valor, now() FROM chegou ON CONFLICT DO NOTHING", [grupo])
        lidos = ", ".join(f"try_cast(json_extract_string(v, '$.dado.{c}') AS {tipos[c]}) AS {c}" for c in campos)
        db.execute(
            f"""CREATE OR REPLACE TEMP TABLE lidas AS SELECT *, CASE WHEN op = 'put' THEN {motivo(tabela)} END AS _motivo FROM (
              SELECT indice, epoca, op, chave, valor, to_timestamp(try_cast(json_extract_string(v, '$.enviado_em') AS DOUBLE) / 1000) AS enviada_em, {lidos}
              FROM (SELECT *, CASE WHEN json_valid(valor) THEN valor::JSON END AS v FROM chegou))"""
        )
        db.execute("INSERT INTO quarentena SELECT ?, indice, chave, valor, _motivo, now() FROM lidas WHERE _motivo IS NOT NULL", [grupo])
        nomes = ", ".join(campos)
        db.execute(
            f"""INSERT INTO atual (chave, grupo, epoca, indice, vive, enviada_em, lida_em, {nomes})
              SELECT chave, ?, epoca, indice, op = 'put', enviada_em, now(), {nomes} FROM lidas WHERE _motivo IS NULL
              QUALIFY row_number() OVER (PARTITION BY chave ORDER BY epoca DESC, indice DESC) = 1
              ON CONFLICT (chave) DO UPDATE SET {', '.join(f'{c} = excluded.{c}' for c in ['grupo', 'epoca', 'indice', 'vive', 'enviada_em', 'lida_em', *campos])}
              WHERE excluded.epoca > atual.epoca OR (excluded.epoca = atual.epoca AND excluded.indice > atual.indice)""",
            [grupo],
        )
        db.execute("INSERT INTO posicoes VALUES (?, ?) ON CONFLICT (grupo) DO UPDATE SET indice = greatest(posicoes.indice, excluded.indice)", [grupo, ate])
        db.execute("COMMIT")
    except BaseException:
        db.execute("ROLLBACK")
        raise
    return len(mudancas)


def recomecar(db: duckdb.DuckDBPyConnection, grupo: int, retrato: dict) -> int:
    """O banco já descartou as mudanças que faltavam. Parte de um retrato, e o que não está nele foi apagado enquanto ninguém olhava."""
    vivas = {m["chave"] for m in retrato["dados"]}
    sumiram = [c for (c,) in db.execute("SELECT chave FROM atual WHERE grupo = ? AND vive", [grupo]).fetchall() if c not in vivas]
    epocas = dict(db.execute("SELECT chave, epoca FROM atual WHERE grupo = ?", [grupo]).fetchall())
    apagadas = [{"indice": retrato["indice"], "epoca": epocas[c], "op": "del", "chave": c} for c in sumiram]
    return guardar(db, grupo, retrato["dados"] + apagadas, retrato["indice"])


class Leitor:
    """Lê um grupo. Qualquer nó serve, então troca de nó quando um não responde."""

    def __init__(self, grupo: int, urls: list[str]):
        self.grupo, self.nos, self.no = grupo, itertools.cycle(urls), ""
        self.trocar()

    def trocar(self) -> None:
        self.no = next(self.nos)

    def pedir(self, caminho: str) -> object:
        with urllib.request.urlopen(self.no + caminho, timeout=ESPERA + 10) as r:
            return json.load(r)

    def passo(self, db: duckdb.DuckDBPyConnection, trava: threading.Lock, esperar: int = ESPERA) -> int:
        with trava:
            desde = posicao(db, self.grupo)
        try:
            novas = self.pedir(f"/mudancas?desde={desde}&limite=2000&esperar={esperar}")
        except urllib.error.HTTPError as e:
            if e.code != 410:
                raise
            retrato = self.pedir("/retrato")
            if retrato["indice"] < desde:
                raise ConnectionError("este nó está atrás do que já foi lido") from e
            with trava:
                return recomecar(db, self.grupo, retrato)
        if not novas:
            return 0
        with trava:
            return guardar(db, self.grupo, novas, max(m["indice"] for m in novas))

    def seguir(self, db: duckdb.DuckDBPyConnection, trava: threading.Lock, parar: threading.Event) -> None:
        while not parar.is_set():
            try:
                self.passo(db, trava)
            except (OSError, ValueError) as e:
                print(f"grupo {self.grupo}: {self.no} não respondeu ({e}); tentando outro nó", file=sys.stderr)
                self.trocar()
                parar.wait(0.2)


def ler_grupos(texto: str) -> dict[int, list[str]]:
    return {int(g.split("=", 1)[0]): [u.strip().rstrip("/") for u in g.split("=", 1)[1].split(",")] for g in texto.split(";")}


def resumo(db: duckdb.DuckDBPyConnection) -> str:
    por = dict(db.execute("SELECT situacao, count(*) FROM tarefas GROUP BY 1 ORDER BY 1").fetchall())
    atraso = db.execute("SELECT quantile_cont(epoch_ms(lida_em) - epoch_ms(enviada_em), 0.95) FROM tarefas WHERE lida_em > now() - INTERVAL 10 SECOND").fetchone()[0]
    return f"{sum(por.values())} tarefas: {', '.join(f'{n} {s}' for s, n in por.items())}" + (f". Atraso: {atraso:.0f} ms em 95% das últimas" if atraso is not None else "")


def conferir(vivo: Path = VIVO, banco: Path = BANCO) -> list[tuple]:
    """Compara com a carga diária. Os dois caminhos precisam chegar ao mesmo estado."""
    campos = ", ".join(c for c in TABELA.campos)
    with duckdb.connect() as db:
        db.execute("SET TimeZone = 'UTC'")
        db.execute(f"ATTACH '{vivo}' AS vivo (READ_ONLY)")
        db.execute(f"ATTACH '{banco}' AS lote (READ_ONLY)")
        db.execute(f"CREATE TEMP TABLE diario AS SELECT {campos} FROM lote.{TABELA.destino} QUALIFY row_number() OVER (PARTITION BY tarefa_id ORDER BY n DESC) = 1")
        db.execute(f"CREATE TEMP TABLE agora AS SELECT {campos} FROM vivo.tarefas")
        return db.execute("SELECT 'só ao vivo', * FROM (FROM agora EXCEPT FROM diario) UNION ALL SELECT 'só na carga diária', * FROM (FROM diario EXCEPT FROM agora)").fetchall()


def principal() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    c = p.add_subparsers(dest="comando", required=True)
    s = c.add_parser("seguir")
    s.add_argument("--grupos", default="1=http://localhost:8001", help="1=url,url;2=url,url")
    c.add_parser("conferir")
    a = p.parse_args()
    if a.comando == "conferir":
        diferentes = conferir()
        if diferentes:
            print(*diferentes[:20], sep="\n")
            sys.exit(f"{len(diferentes)} linhas diferentes")
        print("Ao vivo e carga diária chegaram ao mesmo estado.")
        return
    db, trava, parar = abrir(), threading.Lock(), threading.Event()
    for g, urls in ler_grupos(a.grupos).items():
        threading.Thread(target=Leitor(g, urls).seguir, args=(db, trava, parar), daemon=True).start()
    antes = ""
    try:
        while True:
            time.sleep(1)
            with trava:
                agora = resumo(db)
            if agora != antes:
                print(antes := agora, flush=True)
    except KeyboardInterrupt:
        parar.set()


if __name__ == "__main__":
    principal()
