"""Calcula as métricas do dicionário. Nenhuma página escreve a própria conta."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import duckdb
import yaml

DIMENSOES = {
    "projeto": ("dim_projeto", "projeto_id", "nome"),
    "versao": ("dim_versao", "versao_id", "versao"),
    "modulo": ("dim_modulo", "modulo_id", "nome"),
    "guia": ("dim_guia", "guia_id", "titulo"),
    "maquina": ("dim_maquina", "maquina_id", "maquina"),
    "categoria": ("dim_estabelecimento", "estabelecimento_id", "categoria"),
    "sistema": ("dim_navegador", "navegador_id", "sistema"),
    "repositorio": ("dim_repositorio", "repositorio_id", "nome"),
    "erro": ("dim_erro", "erro_id", "mensagem"),
}


class Medidor:
    def __init__(self, db: duckdb.DuckDBPyConnection, dicionario: Path = Path(__file__).parent / "metricas.yml"):
        self.db = db
        self.metricas = yaml.safe_load(dicionario.read_text())

    def _consulta(self, nome: str, inicio: date, fim: date, coluna: str, juncao: str, filtros: dict) -> list[tuple]:
        m = self.metricas[nome]
        onde = [f"({m['onde']})"] if m.get("onde") else []
        valores = {"fim": fim}
        if m.get("retrato"):
            onde += [f"f.{m['dia']} <= $fim", f"({m['retrato']})"]
        else:
            onde.append(f"f.{m['dia']} BETWEEN $inicio AND $fim")
            valores["inicio"] = inicio
        for i, (campo, valor) in enumerate(filtros.items()):
            onde.append(f"f.{campo} = $v{i}")
            valores[f"v{i}"] = valor
        agrupar = f"GROUP BY {coluna}" if coluna else ""
        return self.db.execute(
            f"SELECT {coluna + ', ' if coluna else ''}{m['sql']} FROM ouro.{m['tabela']} f {juncao} WHERE {' AND '.join(onde)} {agrupar}", valores
        ).fetchall()

    def valor(self, nome: str, inicio: date, fim: date, **filtros) -> float | None:
        v = self._consulta(nome, inicio, fim, "", "", filtros)[0][0]
        return None if v is None else float(v)

    def comparar(self, nome: str, inicio: date, fim: date, **filtros) -> tuple[float | None, float | None]:
        tamanho = (fim - inicio).days + 1
        return self.valor(nome, inicio, fim, **filtros), self.valor(nome, inicio - timedelta(days=tamanho), inicio - timedelta(days=1), **filtros)

    def por(self, nome: str, dimensao: str, inicio: date, fim: date, **filtros) -> list[tuple[str, float]]:
        tabela, chave, rotulo = DIMENSOES[dimensao]
        r = self._consulta(nome, inicio, fim, f"d.{rotulo}", f"JOIN ouro.{tabela} d ON d.{chave} = f.{chave}", filtros)
        return sorted(((a, float(b)) for a, b in r if b is not None), key=lambda x: -x[1])

    def por_dia(self, nome: str, inicio: date, fim: date, **filtros) -> list[tuple[date, float]]:
        achados = dict(self._consulta(nome, inicio, fim, f"f.{self.metricas[nome]['dia']}", "", filtros))
        return [(d, float(achados.get(d) or 0)) for d in (inicio + timedelta(days=i) for i in range((fim - inicio).days + 1))]
