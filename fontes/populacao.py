"""População estimada de cada município, pelo IBGE, para comparar cidades de tamanhos diferentes."""

from __future__ import annotations

import csv
import json
import subprocess
from pathlib import Path

from fontes.anatel import CHEGADA

ORIGEM = "https://servicodados.ibge.gov.br/api/v3/agregados/6579/periodos/-1/variaveis/9324?localidades=N6[all]"


def ler(resposta: str) -> list[tuple[str, int, int]]:
    linhas = []
    for s in json.loads(resposta)[0]["resultados"][0]["series"]:
        (ano, valor), = s["serie"].items()
        if valor.isdigit():
            linhas.append((s["localidade"]["id"], int(ano), int(valor)))
    return sorted(linhas)


def atualizar(pasta: Path = CHEGADA) -> int:
    resposta = subprocess.run(["curl", "-fsSL", "--globoff", "--compressed", "--retry", "5", "--retry-all-errors", ORIGEM], check=True, capture_output=True, text=True).stdout
    linhas = ler(resposta)
    if len(linhas) < 5500:
        raise ValueError(f"vieram só {len(linhas)} municípios do IBGE")
    with (pasta / "populacao.csv").open("w", newline="") as f:
        csv.writer(f, lineterminator="\n").writerows([("municipio", "ano", "pessoas"), *linhas])
    return len(linhas)


if __name__ == "__main__":
    print(f"{atualizar()} municípios")
