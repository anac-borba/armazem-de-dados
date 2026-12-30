"""Estraga as transformações de propósito, uma por vez, e conta quantos estragos os testes percebem."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from pathlib import Path

import duckdb

from armazem.carregar import BANCO
from armazem.contratos import RAIZ

PROJETO, RESULTADO = RAIZ / "transformacao", RAIZ / "docs/mutacoes.json"
TROCAS = [
    ("repetição deixada passar", r"\nqualify row_number\(\)[^\n]*= 1", ""),
    ("filtro retirado", r"\bwhere (?!\{%)[^\n()]+(?=\n|$)", ""),
    ("linha sem par descartada", r"\bleft join\b", "join"),
    ("ordem invertida", r"\bdesc\) = 1", ") = 1"),
    ("linhas iguais fundidas", r"\bunion all\b", "union"),
    ("soma trocada por máximo", r"\bsum\(", "max("),
    ("contagem sem distinguir", r"count\(distinct ", "count("),
    ("limite incluído ou excluído", r" >= ", " > "),
    ("limite incluído ou excluído", r"(?<!<) < (?!>)", " <= "),
    ("condição afrouxada", r" and (?!\d|e\.|t\.data)", " or "),
    ("comparação invertida", r" = '(passou|falhou|leased|done|gasto|saida)'", r" <> '\1'"),
    ("unidade errada", r"/ 60\b", "/ 6"),
    ("unidade errada", r"/ 1000\.0", "/ 100.0"),
    ("fuso errado", r"INTERVAL 3 HOUR", "INTERVAL 2 HOUR"),
    ("prazo errado", r"interval 7 day", "interval 8 day"),
    ("prazo errado", r"interval 24 hour", "interval 48 hour"),
    ("um a menos", r" \+ 1\b", ""),
]


@dataclass
class Estrago:
    arquivo: str
    linha: int
    tipo: str
    antes: str
    resultado: str = ""
    quem: str = ""


def achar() -> list[tuple[Estrago, str]]:
    achados = []
    for sql in [*sorted((PROJETO / "models").rglob("*.sql")), PROJETO / "macros/comuns.sql"]:
        texto = sql.read_text()
        for tipo, padrao, novo in TROCAS:
            for m in re.finditer(padrao, texto):
                trecho = m.group(0).strip()
                achados.append((Estrago(str(sql.relative_to(PROJETO)), texto[: m.start()].count("\n") + 1, tipo, trecho[:90]), texto[: m.start()] + m.expand(novo) + texto[m.end() :]))
    return achados


def dbt(projeto: Path, banco: Path, *args: str) -> list[dict]:
    env = {**os.environ, "ARMAZEM": str(banco), "DBT_PROFILES_DIR": "."}
    subprocess.run(["dbt", "--quiet", *args, "--target-path", str(banco.parent / "alvo")], cwd=projeto, env=env, capture_output=True, text=True)
    return json.loads((banco.parent / "alvo/run_results.json").read_text())["results"]


def retrato(banco: Path) -> dict[str, str]:
    with duckdb.connect(str(banco), read_only=True) as db:
        tabelas = db.execute("SELECT table_schema || '.' || table_name FROM information_schema.tables WHERE table_schema IN ('ouro', 'painel') ORDER BY 1").fetchall()
        return {t: str(db.execute(f"SELECT count(*), sum(hash(COLUMNS(*)::VARCHAR)::HUGEINT) FROM {t}").fetchone()) for (t,) in tabelas}


def provar(estrago: Estrago, sql: str, certo: dict[str, str], limpo: Path) -> Estrago:
    with tempfile.TemporaryDirectory() as pasta:
        projeto, banco = Path(pasta) / "projeto", Path(pasta) / "a.duckdb"
        shutil.copytree(PROJETO, projeto, ignore=shutil.ignore_patterns("target", "logs"))
        shutil.copy(limpo, banco)
        (projeto / estrago.arquivo).write_text(sql)
        ruins = [r for r in dbt(projeto, banco, "build", "--full-refresh") if r["status"] in ("fail", "error")]
        if ruins:
            estrago.resultado, estrago.quem = "percebido", ruins[0]["unique_id"].split(".")[2]
        else:
            estrago.resultado = "sem efeito" if retrato(banco) == certo else "escapou"
    return estrago


def principal(limite: int | None = None, filtro: str = "") -> list[Estrago]:
    with tempfile.TemporaryDirectory() as pasta:
        limpo = Path(pasta) / "limpo.duckdb"
        shutil.copy(BANCO, limpo)
        ruins = [r["unique_id"] for r in dbt(PROJETO, limpo, "build", "--full-refresh") if r["status"] in ("fail", "error")]
        assert not ruins, f"os testes já falham sem estrago nenhum: {ruins}"
        certo = retrato(limpo)
        achados = [x for x in achar() if filtro in x[0].arquivo][:limite]
        with ThreadPoolExecutor(max(1, (os.cpu_count() or 2))) as fila:
            return list(fila.map(lambda x: provar(*x, certo, limpo), achados))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--limite", type=int)
    p.add_argument("--filtro", default="", help="parte do nome do arquivo")
    p.add_argument("--guardar", action="store_true")
    p.add_argument("--minimo", type=float, default=0)
    a = p.parse_args()
    todos = principal(a.limite, a.filtro)
    contam = [e for e in todos if e.resultado != "sem efeito"]
    nota = 100 * sum(e.resultado == "percebido" for e in contam) / max(len(contam), 1)
    for e in todos:
        if e.resultado == "escapou":
            print(f"escapou  {e.arquivo}:{e.linha}  {e.tipo}: {e.antes}")
    print(f"{len(todos)} estragos, {len(todos) - len(contam)} sem efeito nestes dados. Dos {len(contam)} que mudam algum número, os testes perceberam {nota:.0f}%.")
    if a.guardar:
        RESULTADO.write_text(json.dumps({"antes": 24.1, "nota": round(nota, 1), "estragos": [asdict(e) for e in todos]}, ensure_ascii=False, indent=1) + "\n")
    raise SystemExit(nota < a.minimo)
