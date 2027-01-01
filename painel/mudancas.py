"""Compara o último mês da Anatel com os doze anteriores e escreve o que saiu do costume."""

from __future__ import annotations

from dataclasses import dataclass
from statistics import median

import duckdb

from armazem.anatel import BANCO
from painel.graficos import MESES, numero
from painel.reclamacoes import Reclamacoes, marca

MINIMO, PARTE, DESVIOS = 300, 0.12, 3


@dataclass(frozen=True)
class Mudanca:
    grupo: str
    nome: str
    agora: int
    costume: int

    @property
    def parte(self) -> float:
        return self.agora / self.costume - 1

    def frase(self) -> str:
        nome = {"empresa": marca(self.nome), "total": "O total de reclamações"}.get(self.grupo, self.nome)
        return f"{nome}: {numero(self.agora)}, {numero(abs(100 * self.parte))}% {'acima' if self.parte > 0 else 'abaixo'} do costume ({numero(self.costume)})."


def fora_do_costume(valores: list[float], dias: list[int]) -> tuple[bool, float]:
    """O último valor contra os anteriores, por dia, porque fevereiro é mais curto que março."""
    por_dia = [v / d for v, d in zip(valores, dias, strict=True)]
    antes, agora = por_dia[:-1], por_dia[-1]
    meio = median(antes)
    varia = 1.4826 * median(abs(x - meio) for x in antes)
    costume = meio * dias[-1]
    longe = abs(agora - meio) > max(DESVIOS * varia, PARTE * meio) and abs(valores[-1] - costume) >= MINIMO
    return longe, costume


def mudancas(r: Reclamacoes) -> list[Mudanca]:
    meses = r.linhas("SELECT mes_id, dias FROM ouro.dim_mes ORDER BY mes_id DESC LIMIT 13")[::-1]
    if len(meses) < 13:
        return []
    dias, achadas = [m["dias"] for m in meses], []
    for grupo, campo in (("total", "'total'"), ("tema", "tema"), ("empresa", "empresa"), ("problema", "problema")):
        series: dict[str, dict] = {}
        for x in r.linhas(f"SELECT {campo} AS nome, mes_id, sum(quantidade)::BIGINT AS n FROM tudo WHERE mes_id >= $de AND empresa <> 'OUTRAS EMPRESAS' GROUP BY ALL", de=meses[0]["mes_id"]):
            series.setdefault(x["nome"], {})[x["mes_id"]] = x["n"]
        for nome, s in series.items():
            longe, costume = fora_do_costume([s.get(m["mes_id"], 0) for m in meses], dias)
            if longe and costume:
                achadas.append(Mudanca(grupo, nome, s.get(r.fim, 0), round(costume)))
    return sorted(achadas, key=lambda m: -abs(m.agora - m.costume))


def nota(r: Reclamacoes) -> str:
    todas = mudancas(r)
    titulo = f"# O que mudou em {MESES[r.fim.month - 1]}. de {r.fim.year}\n\n"
    if not todas:
        return titulo + "Nada saiu do costume dos doze meses anteriores.\n"
    return titulo + "Comparado com os doze meses anteriores, por dia do mês:\n\n" + "\n".join(f"- {m.frase()}" for m in todas[:8]) + "\n"


if __name__ == "__main__":
    with duckdb.connect(str(BANCO), read_only=True) as db:
        print(nota(Reclamacoes(db)))
