"""Acha nomes escritos de jeitos diferentes que são a mesma coisa, e mede quanto cada jeito de procurar acerta."""

from __future__ import annotations

import json
import re
import time
import unicodedata
from collections import Counter, defaultdict
from itertools import combinations
from math import ceil, log

import duckdb

from armazem.contratos import RAIZ
from fontes.nomes_sujos import inventar

RESULTADO = RAIZ / "docs/duplicados.json"
RUIDO = re.compile(r"^(pix (enviado|recebido|qrs)|compra( cartao| no debito)?|pag|mp|pagamento)\b|\b(ltda|me|eireli|sa|s a|comercio|brasil|br|goiania|anapolis|sao paulo|brasilia|go|df|sp)\b(?=( (ltda|me|go|df|sp|br|\d+))*$)|\b\d{3,}\b")
LIGACOES = {"de", "do", "da", "dos", "das", "e"}
Pares = dict[tuple[int, int], float]


def simples(nome: str) -> str:
    t = unicodedata.normalize("NFD", nome).encode("ascii", "ignore").decode().lower()
    t = " ".join(re.sub(r"[^a-z0-9]+", " ", t).split())
    while (limpo := " ".join(RUIDO.sub(" ", t).split())) not in (t, ""):
        t = limpo
    return " ".join(p for p in t.split() if p not in LIGACOES)


def pedacos(texto: str) -> frozenset[str]:
    return frozenset(p[i : i + 3] for p in (f"  {palavra} " for palavra in texto.split()) for i in range(len(p) - 2))


def iguais(textos: list[str], corte: float = 1.0) -> tuple[Pares, int]:
    grupos = defaultdict(list)
    for i, t in enumerate(textos):
        grupos[t].append(i)
    return {par: 1.0 for g in grupos.values() for par in combinations(g, 2)}, 0


def letra_a_letra(textos: list[str], corte: float) -> tuple[Pares, int]:
    with duckdb.connect() as db:
        db.execute("CREATE TABLE n (i INTEGER, t VARCHAR)")
        db.executemany("INSERT INTO n VALUES (?, ?)", list(enumerate(textos)))
        r = db.execute("SELECT a.i, b.i, jaro_winkler_similarity(a.t, b.t) AS s FROM n a JOIN n b ON a.i < b.i WHERE s >= ?", [corte]).fetchall()
    return {(a, b): s for a, b, s in r}, len(textos) * (len(textos) - 1) // 2


def por_pedacos(textos: list[str], corte: float) -> tuple[Pares, int]:
    """Junção por similaridade: dois nomes parecidos dividem ao menos um dos pedaços mais raros, então só esses pares são comparados."""
    conjuntos = [pedacos(t) for t in textos]
    raridade = Counter(p for c in conjuntos for p in c)
    ordenados = [sorted(c, key=lambda p: (raridade[p], p)) for c in conjuntos]
    indice, achados, contas = defaultdict(list), {}, 0
    for i in sorted(range(len(textos)), key=lambda i: len(conjuntos[i])):
        a, vistos = conjuntos[i], set()
        for p in ordenados[i][: len(a) - ceil(corte * len(a)) + 1]:
            vistos.update(j for j in indice[p] if len(conjuntos[j]) >= corte * len(a))
            indice[p].append(i)
        for j in vistos:
            contas += 1
            juntos = len(a & conjuntos[j])
            s = juntos / (len(a) + len(conjuntos[j]) - juntos)
            if s >= corte:
                achados[min(i, j), max(i, j)] = s
    return achados, contas


def por_pedacos_raros(textos: list[str], corte: float) -> tuple[Pares, int]:
    """Como a anterior, mas um pedaço raro vale mais do que um comum, e "padaria" quase não conta."""
    conjuntos, total = [pedacos(t) for t in textos], len(textos)
    raridade = Counter(p for c in conjuntos for p in c)
    peso = {p: log(1 + total / n) for p, n in raridade.items()}
    tamanho = [sum(peso[p] for p in c) for c in conjuntos]
    indice, achados, contas = defaultdict(list), {}, 0
    for i, a in enumerate(conjuntos):
        folga, vistos = (1 - corte) * tamanho[i], set()
        for p in sorted(a, key=lambda p: (-peso[p], p)):
            if folga < -1e-9:
                break
            vistos.update(indice[p])
            folga -= peso[p]
        for p in a:
            indice[p].append(i)
        for j in vistos:
            contas += 1
            juntos = sum(peso[p] for p in a & conjuntos[j])
            s = juntos / (tamanho[i] + tamanho[j] - juntos)
            if s >= corte:
                achados[j, i] = s
    return achados, contas


JEITOS = {
    "Nome igual depois de limpo": (iguais, [1.0]),
    "Letra a letra (Jaro-Winkler)": (letra_a_letra, [x / 100 for x in range(84, 100)]),
    "Pedaços de três letras (Jaccard)": (por_pedacos, [x / 100 for x in range(40, 92, 2)]),
    "Pedaços, com peso para os raros": (por_pedacos_raros, [x / 100 for x in range(40, 92, 2)]),
}


def nota(achados: set[tuple[int, int]], certos: set[tuple[int, int]]) -> dict[str, float]:
    bons = len(achados & certos)
    precisao, cobertura = bons / len(achados) if achados else 1.0, bons / len(certos)
    return {"precisao": precisao, "cobertura": cobertura, "f1": 2 * precisao * cobertura / (precisao + cobertura) if bons else 0.0}


def gabarito(donos: list[int]) -> set[tuple[int, int]]:
    grupos = defaultdict(list)
    for i, d in enumerate(donos):
        grupos[d].append(i)
    return {par for g in grupos.values() for par in combinations(g, 2)}


def medir() -> list[dict]:
    """O corte de cada jeito é escolhido num conjunto e a nota sai de outro, com outros nomes sorteados."""
    ajuste, prova = inventar(semente=7), inventar(semente=8)
    textos = {k: [simples(n) for n, _ in lista] for k, lista in (("ajuste", ajuste), ("prova", prova))}
    certos = {k: gabarito([d for _, d in lista]) for k, lista in (("ajuste", ajuste), ("prova", prova))}
    linhas = []
    for nome, (jeito, cortes) in JEITOS.items():
        corte = max(cortes, key=lambda c: nota(set(jeito(textos["ajuste"], c)[0]), certos["ajuste"])["f1"])
        inicio = time.perf_counter()
        achados, contas = jeito(textos["prova"], corte)
        linhas.append({"jeito": nome, "corte": corte, "nomes": len(prova), "contas": contas, "ms": round(1000 * (time.perf_counter() - inicio)), **{k: round(100 * v, 1) for k, v in nota(set(achados), certos["prova"]).items()}})
    return linhas


def suspeitos(nomes: list[str], corte: float) -> list[tuple[str, str, float]]:
    textos = [simples(n) for n in nomes]
    achados = por_pedacos(textos, corte)[0] | iguais(textos)[0]
    return sorted(((nomes[a], nomes[b], round(100 * s)) for (a, b), s in achados.items()), key=lambda x: -x[2])


if __name__ == "__main__":
    medidas = medir()
    for m in medidas:
        print(f"{m['jeito']:34} corte {m['corte']:.2f}  precisão {m['precisao']:5.1f}%  cobertura {m['cobertura']:5.1f}%  F1 {m['f1']:5.1f}  {m['contas']:>7} comparações  {m['ms']} ms")
    RESULTADO.write_text(json.dumps(medidas, ensure_ascii=False, indent=1) + "\n")
