"""Repete as mudanças do Render Farm no KV Raft, como se estivessem acontecendo agora."""

import argparse
import json
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from armazem.contratos import RAIZ


def mudancas(pasta: Path = RAIZ / "dados/chegada/render/mudancas_tarefas") -> list[dict]:
    linhas = [json.loads(x) for a in pasta.glob("*.jsonl") for x in a.open()]
    return sorted(({k: v for k, v in x.items() if not k.startswith("_")} for x in linhas), key=lambda x: x["n"])


def enviar(urls: list[str], dado: dict) -> None:
    """Repetir é seguro: a chave é a tarefa, e as mudanças dela saem uma de cada vez, em ordem."""
    corpo = json.dumps({"enviado_em": round(time.time() * 1000), "dado": dado}).encode()
    for vez in range(200):
        base = urls[vez % len(urls)]
        try:
            alvo = f"{base}/kv/tarefa-{dado['tarefa_id']}"
            for _ in range(4):
                try:
                    urllib.request.urlopen(urllib.request.Request(alvo, corpo, method="PUT"), timeout=5).close()
                    return
                except urllib.error.HTTPError as e:
                    if e.code != 307:
                        raise
                    alvo = e.headers["Location"]
        except OSError:
            time.sleep(0.1)
    raise SystemExit("o cluster não respondeu")


def tocar(urls: list[str], por_segundo: float, juntos: int = 8, limite: int | None = None) -> int:
    todas = mudancas()[:limite]
    filas: list[list[dict]] = [[] for _ in range(juntos)]
    for x in todas:
        filas[x["tarefa_id"] % juntos].append(x)
    inicio, passo = time.monotonic(), juntos / por_segundo

    def fila(itens: list[dict]) -> None:
        for i, x in enumerate(itens):
            time.sleep(max(0, inicio + i * passo - time.monotonic()))
            enviar(urls, x)

    with ThreadPoolExecutor(juntos) as f:
        list(f.map(fila, filas))
    return len(todas)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--urls", default="http://localhost:8001,http://localhost:8002,http://localhost:8003")
    p.add_argument("--por-segundo", type=float, default=200)
    p.add_argument("--limite", type=int)
    a = p.parse_args()
    print(f"{tocar(a.urls.split(','), a.por_segundo, limite=a.limite)} mudanças enviadas")
