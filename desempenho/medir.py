"""Mede duas coisas com o fato de ocorrências ampliado: o que a organização dos arquivos economiza, e a partir de quando o Spark compensa.

Uso: python -m desempenho.medir [linhas em milhões, separadas por vírgula] [--sem-spark]
"""

from __future__ import annotations

import json
import os
import platform
import shutil
import sys
import tempfile
import time
from pathlib import Path
from statistics import median

import duckdb

from armazem.contratos import RAIZ

RODADAS = 5
AMPLIAR = """COPY (
  SELECT o.evento_id + 1000000 * c.i AS evento_id, (o.data_id + ((c.i * 7919 + o.evento_id) % 730)::INTEGER * INTERVAL 1 DAY)::DATE AS data_id, o.hora, o.projeto_id, o.versao_id, o.navegador_id, o.modulo_id,
    md5(o.pessoa || (c.i % 400)) AS pessoa
  FROM base.ouro.fato_ocorrencia o CROSS JOIN range({copias}) c(i) {ordem}
) TO '{destino}' (FORMAT parquet, ROW_GROUP_SIZE 122880 {opcoes})"""
PERGUNTA = "SELECT modulo_id, count(*) AS erros, count(DISTINCT pessoa) AS pessoas FROM read_parquet('{arquivos}'{hive}) WHERE data_id BETWEEN DATE '2027-03-01' AND DATE '2027-03-07' AND projeto_id = 1 GROUP BY 1 ORDER BY 1"
TRANSFORMAR = """SELECT p.nome AS site, m.nome AS modulo, {mes} AS mes, count(*) AS erros, count(DISTINCT o.pessoa) AS pessoas,
  sum(count(*)) OVER (PARTITION BY p.nome, m.nome ORDER BY {mes}) AS acumulado
FROM ocorrencias o JOIN dim_projeto p USING (projeto_id) JOIN dim_modulo m USING (modulo_id) GROUP BY 1, 2, 3 ORDER BY 1, 2, 3"""


def cronometrar(fazer, rodadas: int = RODADAS) -> tuple[float, object]:
    tempos, resultado = [], None
    for _ in range(rodadas):
        t = time.perf_counter()
        resultado = fazer()
        tempos.append(time.perf_counter() - t)
    return median(tempos), resultado


def lidas(db: duckdb.DuckDBPyConnection, sql: str) -> int:
    """Quantas linhas saíram do disco, segundo o próprio plano da consulta."""
    plano = json.loads(db.execute(f"EXPLAIN (ANALYZE, FORMAT json) {sql}").fetchall()[0][1])
    total, fila = 0, [plano] if isinstance(plano, dict) else list(plano)
    while fila:
        n = fila.pop()
        total += n.get("operator_rows_scanned", 0) or 0
        fila += n.get("children", [])
    return total


def organizar(db: duckdb.DuckDBPyConnection, pasta: Path, copias: int) -> list[dict]:
    formas = [
        ("Um arquivo, na ordem de chegada", "solto.parquet", "ORDER BY hash(o.evento_id, c.i)", "", ""),
        ("Um arquivo, ordenado por dia e site", "ordenado.parquet", "ORDER BY data_id, projeto_id", "", ""),
        ("Uma pasta por mês, ordenada por site", "por_mes", "ORDER BY data_id, projeto_id", ", PARTITION_BY (mes)", ", hive_partitioning = true"),
    ]
    r, certo = [], None
    for nome, destino, ordem, opcoes, hive in formas:
        sql = AMPLIAR.format(copias=copias, ordem=ordem, destino=pasta / destino, opcoes=opcoes)
        if opcoes:
            sql = sql.replace("AS pessoa\n", "AS pessoa, strftime((o.data_id + ((c.i * 7919 + o.evento_id) % 730)::INTEGER * INTERVAL 1 DAY)::DATE, '%Y-%m') AS mes\n")
        db.execute(sql)
        arquivos = f"{pasta / destino}/*/*.parquet" if opcoes else str(pasta / destino)
        pergunta = PERGUNTA.format(arquivos=arquivos, hive=hive)
        if hive:
            pergunta = pergunta.replace("WHERE ", "WHERE mes = '2027-03' AND ")
        tempo, resposta = cronometrar(lambda: db.execute(pergunta).fetchall())  # noqa: B023
        certo = certo or resposta
        assert resposta == certo and certo, "as três formas têm que dar a mesma resposta"
        tamanho = sum(a.stat().st_size for a in ([pasta / destino] if not opcoes else (pasta / destino).rglob("*.parquet")))
        r.append({"forma": nome, "ms": round(tempo * 1000, 1), "lidas": lidas(db, pergunta), "mb": round(tamanho / 1e6)})
    return r


def comparar_spark(db: duckdb.DuckDBPyConnection, pasta: Path, tamanhos: list[int]) -> list[dict]:
    from pyspark.sql import SparkSession

    base = db.execute("SELECT count(*) FROM base.ouro.fato_ocorrencia").fetchone()[0]
    t = time.perf_counter()
    spark = SparkSession.builder.master("local[*]").appName("armazem").config("spark.driver.memory", "4g").config("spark.ui.enabled", "false").config("spark.sql.shuffle.partitions", str(os.cpu_count() * 2)).getOrCreate()
    spark.sparkContext.setLogLevel("ERROR")
    ligar, r = time.perf_counter() - t, []
    for d in ("dim_projeto", "dim_modulo"):
        db.execute(f"COPY base.ouro.{d} TO '{pasta / d}.parquet' (FORMAT parquet)")
        db.execute(f"CREATE OR REPLACE VIEW {d} AS SELECT * FROM '{pasta / d}.parquet'")
        spark.read.parquet(str(pasta / f"{d}.parquet")).createOrReplaceTempView(d)
    for milhoes in tamanhos:
        copias, alvo = max(1, round(milhoes * 1e6 / base)), pasta / f"spark-{milhoes}.parquet"
        db.execute(AMPLIAR.format(copias=copias, ordem="", destino=alvo, opcoes=""))
        db.execute(f"CREATE OR REPLACE VIEW ocorrencias AS SELECT * FROM '{alvo}'")
        spark.read.parquet(str(alvo)).createOrReplaceTempView("ocorrencias")
        no_duck, a = cronometrar(lambda: db.execute(TRANSFORMAR.format(mes="strftime(o.data_id, '%Y-%m')")).fetchall(), 3)
        no_spark, b = cronometrar(lambda: [tuple(x) for x in spark.sql(TRANSFORMAR.format(mes="date_format(o.data_id, 'yyyy-MM')")).collect()], 3)
        assert [tuple(map(str, x)) for x in a] == [tuple(map(str, x)) for x in b], "os dois motores têm que dar o mesmo resultado"
        r.append({"linhas": copias * base, "duckdb": round(no_duck, 2), "spark": round(no_spark, 2)})
        alvo.unlink()
    spark.stop()
    return [{"ligar_spark": round(ligar, 1)}, *r]


def principal() -> None:
    argumentos = [a for a in sys.argv[1:] if not a.startswith("--")]
    tamanhos = [int(x) for x in (argumentos[0] if argumentos else "1,10,50").split(",")]
    pasta = Path(tempfile.mkdtemp(prefix="desempenho-"))
    try:
        with duckdb.connect() as db:
            db.execute("SET memory_limit = '3GB'")
            db.execute(f"ATTACH '{RAIZ / 'dados/armazem.duckdb'}' AS base (READ_ONLY)")
            copias = round(20e6 / db.execute("SELECT count(*) FROM base.ouro.fato_ocorrencia").fetchone()[0])
            r = {"maquina": f"{platform.machine()}, {os.cpu_count()} núcleos", "duckdb": duckdb.__version__, "organizar": organizar(db, pasta, copias)}
            if "--sem-spark" not in sys.argv:
                r["spark"] = comparar_spark(db, pasta, tamanhos)
        print(json.dumps(r, ensure_ascii=False, indent=2))
    finally:
        shutil.rmtree(pasta, ignore_errors=True)


if __name__ == "__main__":
    principal()
