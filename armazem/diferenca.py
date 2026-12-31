"""Compara dois armazéns e conta quais números mudaram: tabelas, colunas e métricas.

Uso: python -m armazem.diferenca antes.duckdb depois.duckdb [métricas de antes]
"""

from __future__ import annotations

import sys
from collections.abc import Iterable
from pathlib import Path

import duckdb

from painel.medidor import Medidor


def colunas(db: duckdb.DuckDBPyConnection) -> dict[str, dict[str, str]]:
    r: dict[str, dict[str, str]] = {}
    for esquema, tabela, coluna, tipo in db.execute("SELECT schema_name, table_name, column_name, data_type FROM duckdb_columns() WHERE schema_name IN ('ouro', 'painel') ORDER BY ALL").fetchall():
        r.setdefault(f"{esquema}.{tabela}", {})[coluna] = tipo
    return r


def retrato(db: duckdb.DuckDBPyConnection, tabela: str, cols: Iterable[str]) -> dict[str, tuple]:
    """Uma marca por coluna, que não depende da ordem das linhas."""
    partes = "".join(f", sum(hash(\"{c}\"::VARCHAR)::HUGEINT), count(\"{c}\")" for c in cols)
    linha = db.execute(f"SELECT count(*){partes} FROM {tabela}").fetchone()
    return {"": (linha[0],), **{c: linha[1 + 2 * i:3 + 2 * i] for i, c in enumerate(cols)}}


def meses(m: Medidor, nome: str) -> dict[str, float | None]:
    d = m.metricas[nome]
    dias = m.db.execute(f"SELECT DISTINCT date_trunc('month', {d['dia']})::DATE, last_day({d['dia']}) FROM ouro.{d['tabela']} WHERE {d['dia']} IS NOT NULL ORDER BY 1").fetchall()
    return {str(a)[:7]: m.valor(nome, a, b) for a, b in dias}


def perto(a: float | None, b: float | None) -> bool:
    return a == b or (a is not None and b is not None and abs(a - b) <= 1e-9 * max(1, abs(a), abs(b)))


def comparar(antes: Path, depois: Path, dicionario_antes: Path | None = None) -> str:
    with duckdb.connect(str(antes), read_only=True) as a, duckdb.connect(str(depois), read_only=True) as b:
        ca, cb = colunas(a), colunas(b)
        linhas, tabelas = [], []
        tabelas += [f"- **Nova tabela** `{t}`, com {b.execute(f'SELECT count(*) FROM {t}').fetchone()[0]} linhas" for t in cb.keys() - ca.keys()]
        tabelas += [f"- **Tabela removida** `{t}`" for t in ca.keys() - cb.keys()]
        for t in sorted(ca.keys() & cb.keys()):
            mudou = [f"nova coluna `{c}`" for c in cb[t] if c not in ca[t]] + [f"sem a coluna `{c}`" for c in ca[t] if c not in cb[t]]
            mudou += [f"`{c}` era {ca[t][c]} e virou {cb[t][c]}" for c in ca[t] if c in cb[t] and ca[t][c] != cb[t][c]]
            comuns = [c for c in ca[t] if cb[t].get(c) == ca[t][c]]
            ra, rb = retrato(a, t, comuns), retrato(b, t, comuns)
            if ra[""] != rb[""]:
                mudou.append(f"de {ra[''][0]} para {rb[''][0]} linhas")
            else:
                diferentes = [f"`{c}`" for c in comuns if ra[c] != rb[c]]
                if diferentes:
                    mudou.append(f"valores diferentes em {', '.join(diferentes)}")
            if mudou:
                tabelas.append(f"- `{t}`: {'; '.join(mudou)}")
        ma, mb = Medidor(a, dicionario_antes) if dicionario_antes else Medidor(a), Medidor(b)
        for nome, d in mb.metricas.items():
            if nome not in ma.metricas:
                linhas.append(f"| {d['nome']} | todos | não existia | nova |")
                continue
            va, vb = meses(ma, nome), meses(mb, nome)
            for mes in sorted(va.keys() | vb.keys()):
                x, y = va.get(mes), vb.get(mes)
                if not perto(x, y):
                    linhas.append(f"| {d['nome']} | {mes} | {'vazio' if x is None else f'{x:,.2f}'} | {'vazio' if y is None else f'{y:,.2f}'} |")
        linhas += [f"| {ma.metricas[n]['nome']} | todos | existia | removida |" for n in ma.metricas if n not in mb.metricas]
    if not tabelas and not linhas:
        return "### O que muda nos números\n\nNada. As tabelas e as métricas ficaram iguais.\n"
    texto = "### O que muda nos números\n\n"
    texto += f"| Métrica | Mês | Antes | Depois |\n|---|---|---|---|\n{chr(10).join(linhas[:60])}\n\n" if linhas else "Nenhuma métrica mudou.\n\n"
    if len(linhas) > 60:
        texto += f"E mais {len(linhas) - 60} linhas.\n\n"
    return texto + ("**Tabelas**\n\n" + "\n".join(tabelas) + "\n" if tabelas else "Nenhuma tabela mudou.\n")


if __name__ == "__main__":
    print(comparar(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]) if len(sys.argv) > 3 else None))
