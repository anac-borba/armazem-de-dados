"""Segue cada métrica até a origem, pelo mapa que o dbt escreve quando monta o modelo."""

from __future__ import annotations

import json
from functools import cached_property
from pathlib import Path

import yaml

from armazem.contratos import RAIZ, ler


class Linhagem:
    def __init__(self, mapa: Path = RAIZ / "transformacao/target/manifest.json", metricas: Path = Path(__file__).parent / "metricas.yml"):
        m = json.loads(mapa.read_text())
        self.pais = {k: [p for p in v if p.split(".")[0] in ("model", "source")] for k, v in m["parent_map"].items()}
        self.modelos = {k.split(".")[-1]: k for k in m["nodes"] if k.startswith("model.")}
        self.metricas = yaml.safe_load(metricas.read_text())
        contratos, tabelas = ler()
        nomes = {c["fonte"]: c["sistema"] for c in contratos}
        self.sistemas = {t.destino.split(".")[1]: nomes[t.fonte] for t in tabelas}

    def caminho(self, modelo: str) -> tuple[list[str], list[str]]:
        """Tabelas do armazém e tabelas de origem por onde o dado passou."""
        vistos, fila = [], [self.modelos[modelo]]
        while fila:
            atual = fila.pop(0)
            if atual not in vistos:
                vistos.append(atual)
                fila += self.pais.get(atual, [])
        nomes = lambda tipo: [v.split(".")[-1] for v in vistos if v.startswith(tipo)]
        return nomes("model"), sorted(nomes("source"))

    @cached_property
    def por_origem(self) -> dict[str, list[str]]:
        r: dict[str, list[str]] = {}
        for chave, m in self.metricas.items():
            for origem in self.caminho(m["tabela"])[1]:
                r.setdefault(origem, []).append(chave)
        return r
