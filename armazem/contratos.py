from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Tabela:
    fonte: str
    nome: str
    campos: dict[str, dict]
    chave: list[str]
    regras: dict[str, str]
    descricao: str
    grao: str
    guarda: str
    banco: str = "armazem"

    @property
    def destino(self) -> str:
        return f"bronze.{self.fonte}_{self.nome}"


def ler(pasta: Path = RAIZ / "contratos") -> tuple[list[dict], list[Tabela]]:
    contratos = [yaml.safe_load(p.read_text()) for p in sorted(pasta.glob("*.yml"))]
    tabelas = [
        Tabela(c["fonte"], nome, t["campos"], t["chave"], t.get("regras", {}), t["descricao"], t["grao"], t["guarda"], c.get("banco", "armazem"))
        for c in contratos
        for nome, t in c["tabelas"].items()
    ]
    return contratos, sorted(tabelas, key=lambda t: "site desconhecido" in t.regras)
