"""Planta erros conhecidos na base real da Anatel e mede quantos cada tipo de conferência acha.

Aprende com 2023 e 2024, escolhe os cortes em 2025 e mede em 2026, que não foi usado para decidir nada.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from random import Random
from statistics import mean

import duckdb

from armazem.anatel import BANCO, contrato
from armazem.carregar import motivo
from armazem.contratos import RAIZ

RESULTADO = RAIZ / "docs/plantados.json"
LISTAS = {
    "canal": ["call center", "usuário web", "mobile app", "whatsapp", "whatsapp com at", "sei"],
    "condicao": ["nova", "reaberta"],
    "tipo": ["reclamação", "denúncia", "denúncia anônima", "pedido de informação", "sugestão", "outras manifestações"],
    "servico": ["smp_pós", "smp_pré", "scm", "stfc", "seac", "outros"],
}
JEITOS = ["O básico", "Com o que o histórico ensina"]
LINHA = {
    "Campo vazio": ("true", "{c} = NULL", ["canal", "servico", "empresa", "assunto", "problema"]),
    "Mês que não existe": ("true", "mes = 13", [""]),
    "Mês que ainda não chegou": ("true", "ano = ano + 1", [""]),
    "Colunas trocadas": ("true", "canal = condicao, condicao = canal", [""]),
    "Estado de outro lugar": ("uf NOT IN ('GO', 'BA')", "uf = {v}", ["'GO'", "'BA'"]),
    "Código de outro município": ("municipio NOT IN ('5208707', '3550308')", "municipio = {v}", ["'5208707'", "'3550308'"]),
    "Nome digitado errado": ("length({c}) > 5", "{c} = troca({c}, sorte)", ["cidade", "empresa", "problema"]),
    "Letras trocadas na conversão": ("estragar({c}) <> {c}", "{c} = estragar({c})", ["cidade", "problema"]),
    "Problema de outro assunto": ("assunto <> 'Portabilidade' AND problema <> 'Outros'", "assunto = 'Portabilidade'", [""]),
    "Serviço de outra linha": ("servico IN ('SMP_Pós', 'SCM', 'STFC')", "servico = CASE servico WHEN 'SMP_Pós' THEN 'SeAC' WHEN 'SCM' THEN 'SMP_Pré' ELSE 'SCM' END", [""]),
    "Dois zeros a mais na quantidade": ("true", "quantidade = quantidade * 100", [""]),
    "Linha copiada": ("true", "", [""]),
}
GRUPO = {"Estado que não chegou": ("uf", 0.0), "Estado com um terço a menos": ("uf", 0.67), "Empresa em dobro": ("empresa", 2.0)}


def abrir(banco: Path = BANCO) -> duckdb.DuckDBPyConnection:
    db = duckdb.connect()
    db.execute(f"ATTACH '{banco}' AS a (READ_ONLY)")
    db.create_function("troca", lambda t, s: trocar(t, s), ["VARCHAR", "DOUBLE"], "VARCHAR")
    db.create_function("estragar", lambda t: t.encode("cp850", "ignore").decode("cp1252", "ignore"), ["VARCHAR"], "VARCHAR")
    db.execute("""CREATE TABLE tudo AS SELECT row_number() OVER () AS n, * EXCLUDE (_arquivo) FROM a.bronze.anatel_reclamacoes WHERE _arquivo = 'atual' AND ano >= 2023""")
    db.execute("DETACH a")
    return db


def trocar(texto: str, sorte: float) -> str:
    r = Random(sorte)
    i = r.randrange(1, len(texto) - 2)
    while texto[i].lower() == texto[i + 1].lower() and len(set(texto[1:].lower())) > 1:
        i = r.randrange(1, len(texto) - 1)
    return texto[:i] + texto[i + 1] + texto[i] + texto[i + 2 :] if r.random() < 0.5 else texto[:i] + texto[i + 1 :]


def plantar(db: duckdb.DuckDBPyConnection, ano: int, semente: int, por_tipo: int) -> None:
    db.execute(f"SELECT setseed({semente / 1000})")
    db.execute(f"CREATE OR REPLACE TABLE prova AS SELECT *, NULL::VARCHAR AS erro, random() AS sorte FROM tudo WHERE ano = {ano} ORDER BY n")
    for nome, (onde, muda, variantes) in LINHA.items():
        for v in variantes:
            alvo = f"SELECT n FROM prova WHERE erro IS NULL AND {onde.format(c=v, v=v)} ORDER BY hash(n + {semente}) LIMIT {por_tipo // len(variantes)}"
            if muda:
                db.execute(f"UPDATE prova SET erro = $1, {muda.format(c=v, v=v)} WHERE n IN ({alvo})", [nome])
            else:
                db.execute(f"INSERT INTO prova SELECT * REPLACE ($1 AS erro) FROM prova WHERE n IN ({alvo})", [nome])


def aprender(db: duckdb.DuckDBPyConnection, ate: int) -> None:
    db.execute(f"CREATE OR REPLACE VIEW antes AS SELECT * FROM tudo WHERE ano < {ate}")
    db.execute("CREATE OR REPLACE TABLE lugares AS SELECT DISTINCT municipio, uf, lower(cidade) AS cidade FROM antes")
    db.execute("CREATE OR REPLACE TABLE codigos AS SELECT DISTINCT municipio FROM lugares")
    db.execute("CREATE OR REPLACE TABLE pares AS SELECT DISTINCT lower(assunto) AS assunto, lower(problema) AS problema FROM antes")
    db.execute("CREATE OR REPLACE TABLE usos AS SELECT servico, lower(problema) AS problema, count(*) AS vezes FROM antes GROUP BY ALL")
    db.execute("CREATE OR REPLACE TABLE ofertas AS SELECT servico, lower(empresa) AS empresa, count(*) AS vezes FROM antes GROUP BY ALL")
    db.execute("CREATE OR REPLACE TABLE empresas AS SELECT DISTINCT lower(empresa) AS empresa FROM antes")
    db.execute("CREATE OR REPLACE TABLE maiores AS SELECT uf, lower(empresa) AS empresa, max(quantidade) AS maior FROM antes GROUP BY ALL")


def conferir(db: duckdb.DuckDBPyConnection, poucas: int, folga: float) -> None:
    t = contrato()
    basico = [f"({motivo(t)}) IS NOT NULL"] + [f"lower({c}) NOT IN ({', '.join(repr(v) for v in vs)})" for c, vs in LISTAS.items()]
    db.execute(f"""CREATE OR REPLACE TABLE achados AS
    WITH contado AS (
      SELECT *, count(*) OVER (PARTITION BY municipio, uf, lower(cidade)) AS v_lugar, count(*) OVER (PARTITION BY lower(assunto), lower(problema)) AS v_par,
        count(*) OVER (PARTITION BY lower(empresa)) AS v_empresa, count(*) OVER (PARTITION BY servico, lower(problema)) AS v_uso, count(*) OVER (PARTITION BY servico, lower(empresa)) AS v_oferta,
        coalesce({' OR '.join(f'({b})' for b in basico)}, false) AS basico
      FROM prova
    )
    SELECT p.n, p.erro, p.ano, p.mes, p.uf, p.empresa, p.basico,
      list_filter([
        CASE WHEN l.municipio IS NULL AND (c.municipio IS NOT NULL OR v_lugar < {poucas}) THEN 'estado, código e nome do município não combinam' END,
        CASE WHEN a.assunto IS NULL AND v_par < {poucas} THEN 'problema que não é desse assunto' END,
        CASE WHEN e.empresa IS NULL AND v_empresa < {poucas} THEN 'empresa nunca vista' END,
        CASE WHEN u.problema IS NULL AND v_uso < {poucas} THEN 'problema que não existe nesse serviço' END,
        CASE WHEN o.empresa IS NULL AND v_oferta < {poucas} THEN 'serviço que a empresa não vende' END,
        CASE WHEN p.quantidade > greatest(20, {folga} * coalesce(m.maior, 0)) THEN 'quantidade fora do comum' END
      ], lambda x: x IS NOT NULL) AS historico
    FROM contado p
    LEFT JOIN lugares l ON l.municipio = p.municipio AND l.uf = p.uf AND l.cidade = lower(p.cidade)
    LEFT JOIN codigos c ON c.municipio = p.municipio
    LEFT JOIN pares a ON a.assunto = lower(p.assunto) AND a.problema = lower(p.problema)
    LEFT JOIN empresas e ON e.empresa = lower(p.empresa)
    LEFT JOIN usos u ON u.servico = p.servico AND u.problema = lower(p.problema)
    LEFT JOIN ofertas o ON o.servico = p.servico AND o.empresa = lower(p.empresa)
    LEFT JOIN maiores m ON m.uf = p.uf AND m.empresa = lower(p.empresa)""")


def nota_linhas(db: duckdb.DuckDBPyConnection) -> dict:
    por = db.execute("SELECT erro, count(*), count(*) FILTER (basico), count(*) FILTER (basico OR len(historico) > 0) FROM achados GROUP BY 1").fetchall()
    certas = next(x for x in por if x[0] is None)
    return {"tipos": {e: (n, b, h) for e, n, b, h in por if e}, "limpas": certas[1], "falsos": certas[2:]}


def f1(r: dict) -> float:
    total, pegos = sum(x[0] for x in r["tipos"].values()), sum(x[2] for x in r["tipos"].values())
    precisao = pegos / max(pegos + r["falsos"][1], 1)
    return 2 * precisao * (pegos / total) / max(precisao + pegos / total, 1e-9)


def series(db: duckdb.DuckDBPyConnection, campo: str) -> dict[str, dict[int, int]]:
    r: dict[str, dict[int, int]] = {}
    for g, m, q in db.execute(f"SELECT {campo}, ano * 12 + mes - 1, sum(quantidade) FROM tudo GROUP BY ALL").fetchall():
        r.setdefault(g, {})[m] = int(q)
    return r


def volume(db: duckdb.DuckDBPyConnection, ano: int, corte: float, semente: int, vezes: int = 12) -> dict:
    """Uma falha por vez: muda o total de um grupo num mês e compara com os seis meses anteriores dele."""
    sorteio, r = Random(semente), {}
    for campo in ("uf", "empresa"):
        s = {g: v for g, v in series(db, campo).items() if min(v.get(m, 0) for m in range(ano * 12 - 6, ano * 12 + 11)) >= 100}
        brasil = {m: sum(v.get(m, 0) for v in s.values()) for m in range(ano * 12 - 6, ano * 12 + 12)}
        meses = [m for m in range(ano * 12, ano * 12 + 12) if all(m in v for v in s.values())]

        def estranho(v: dict[int, int], m: int, valor: float, brasil: dict[int, int] = brasil) -> bool:
            if valor <= 0:
                return True
            total = brasil[m] - v[m] + valor
            antes = sorted(v[x] / brasil[x] for x in range(m - 6, m))
            costume = (antes[2] + antes[3]) / 2
            return abs(valor / total / costume - 1) > corte

        r[campo] = {"falsos": sum(estranho(v, m, v[m]) for v in s.values() for m in meses), "casos": len(s) * len(meses)}
        for nome, (c, fator) in GRUPO.items():
            if c == campo:
                sorteados = [(sorteio.choice(sorted(s)), sorteio.choice(meses)) for _ in range(vezes)]
                r[nome] = (vezes, sum(estranho(s[g], m, s[g][m] * fator) for g, m in sorteados))
    return r


def f1_volume(r: dict) -> float:
    pegos, total = sum(r[n][1] for n in GRUPO), sum(r[n][0] for n in GRUPO)
    return 2 * pegos / (2 * pegos + total - pegos + r["uf"]["falsos"] + r["empresa"]["falsos"])


def principal(banco: Path = BANCO, rodadas: int = 5, por_tipo: int = 600) -> dict:
    db = abrir(banco)
    aprender(db, 2025)
    plantar(db, 2025, 7, por_tipo)
    notas = {}
    for poucas in (2, 5, 10, 20):
        for folga in (1, 2, 4):
            conferir(db, poucas, folga)
            notas[poucas, folga] = f1(nota_linhas(db))
    poucas, folga = max(notas, key=notas.get)
    corte = max((x / 100 for x in range(10, 65, 5)), key=lambda c: f1_volume(volume(db, 2025, c, 7, 200)))
    aprender(db, 2026)
    linhas, grupos = [], []
    for semente in range(101, 101 + rodadas):
        plantar(db, 2026, semente, por_tipo)
        conferir(db, poucas, folga)
        linhas.append(nota_linhas(db))
        grupos.append(volume(db, 2026, corte, semente, 200))
    media = lambda xs: round(mean(xs), 1)
    tipos = [{"erro": e, "plantados": linhas[0]["tipos"][e][0], "basico": media(100 * r["tipos"][e][1] / r["tipos"][e][0] for r in linhas), "historico": media(100 * r["tipos"][e][2] / r["tipos"][e][0] for r in linhas)} for e in LINHA]
    tipos += [{"erro": e, "plantados": 200, "basico": 0.0, "historico": media(100 * g[e][1] / g[e][0] for g in grupos)} for e in GRUPO]
    db.execute("CREATE OR REPLACE TABLE prova AS SELECT *, NULL::VARCHAR AS erro, 0.5 AS sorte FROM tudo WHERE ano = 2026")
    conferir(db, poucas, folga)
    regras = db.execute("SELECT r, count(*) FROM (SELECT unnest(historico) AS r FROM achados) GROUP BY 1 ORDER BY 2 DESC").fetchall()
    total = lambda i: 100 * mean(sum(x[i] for x in r["tipos"].values()) / sum(x[0] for x in r["tipos"].values()) for r in linhas)
    return {
        "aprendeu": "2023 e 2024 para escolher os cortes, até 2025 para a medida final", "mediu": 2026, "linhas": linhas[0]["limpas"], "rodadas": rodadas,
        "cortes": {"poucas": poucas, "folga": folga, "volume": corte},
        "total": {"basico": round(total(1), 1), "historico": round(total(2), 1)},
        "falsos": {"basico": media(r["falsos"][0] for r in linhas), "historico": media(r["falsos"][1] for r in linhas)},
        "volume": {"casos": grupos[0]["uf"]["casos"] + grupos[0]["empresa"]["casos"], "falsos": grupos[0]["uf"]["falsos"] + grupos[0]["empresa"]["falsos"]},
        "tipos": tipos, "sem_plantar": {r: n for r, n in regras},
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--rodadas", type=int, default=5)
    p.add_argument("--guardar", action="store_true")
    a = p.parse_args()
    r = principal(rodadas=a.rodadas)
    for t in r["tipos"]:
        print(f"{t['erro']:36} {t['basico']:>6}% {t['historico']:>6}%")
    print({k: r[k] for k in ("cortes", "total", "falsos", "volume", "linhas", "sem_plantar")})
    if a.guardar:
        RESULTADO.write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n")
