"""Busca no GitHub o que rodou desde a última leitura e guarda em historico/, que fica no repositório."""

import hashlib
import json
import os
import re
import urllib.parse
import urllib.request
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

from armazem.contratos import RAIZ

DONA = "anac-borba"
REPOSITORIOS = """anac-borba anac-borba.github.io analisador-de-fotografia armazem-de-dados cinema-em-dados comparador-de-continuidade
cora corpora defesas-web dozy espiral gerador-de-lut kv-raft monitor-de-erros previs-3d render-farm""".split()
HISTORICO = RAIZ / "historico/github"
FOLGA = timedelta(days=7)


def paginas(caminho: str, **filtros: str) -> Iterator[dict]:
    url = f"https://api.github.com/repos/{DONA}/{caminho}?{urllib.parse.urlencode({'per_page': 100, **filtros})}"
    cabecalhos = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "armazem-de-dados"}
    if chave := os.environ.get("GITHUB_TOKEN"):
        cabecalhos["Authorization"] = f"Bearer {chave}"
    while url:
        with urllib.request.urlopen(urllib.request.Request(url, headers=cabecalhos), timeout=60) as r:
            corpo, proximo = json.load(r), re.search(r'<([^>]+)>; rel="next"', r.headers.get("Link") or "")
        yield from corpo if isinstance(corpo, list) else corpo.get("workflow_runs", [corpo])
        url = proximo[1] if proximo else None


def execucao(repositorio: str, x: dict) -> dict:
    robo = x["event"] == "dynamic" and "dependabot" in x["path"]
    return {"execucao_id": x["id"], "tentativa": x["run_attempt"], "repositorio": repositorio, "fluxo": "Dependabot" if robo else x["name"], "evento": x["event"], "ramo": x["head_branch"],
            "mudanca": x["head_sha"], "mudanca_em": (x.get("head_commit") or {}).get("timestamp"), "comecou_em": x["run_started_at"], "terminou_em": x["updated_at"], "resultado": x["conclusion"]}


def mudanca(repositorio: str, x: dict) -> dict:
    robo = "[bot]" in (x["commit"]["author"]["name"] or "") or (x.get("author") or {}).get("type") == "Bot"
    return {"mudanca": x["sha"], "repositorio": repositorio, "feita_em": x["commit"]["committer"]["date"], "autor": "robô" if robo else "pessoa"}


def guardadas(tabela: str, historico: Path | None = None) -> list[dict]:
    return [json.loads(linha) for a in sorted(((historico or HISTORICO) / tabela).glob("*.jsonl")) for linha in a.read_text().splitlines()]


def guardar(tabela: str, novas: list[dict], agora: datetime, historico: Path | None = None) -> None:
    if not novas:
        return
    texto = agora.strftime("%Y-%m-%dT%H:%M:%SZ")
    lote = hashlib.sha256(f"{(historico or HISTORICO).name}.{tabela}.{texto}".encode()).hexdigest()[:10]
    pasta = (historico or HISTORICO) / tabela
    pasta.mkdir(parents=True, exist_ok=True)
    with (pasta / f"{texto[:7]}.jsonl").open("a") as f:
        f.writelines(json.dumps({"_extraido_em": texto, "_lote": lote, **x}, ensure_ascii=False) + "\n" for x in novas)


def principal() -> None:
    agora = datetime.now(UTC)
    execucoes, mudancas = guardadas("execucoes"), guardadas("mudancas")
    ja, vistas = {(x["execucao_id"], x["tentativa"]) for x in execucoes}, {(x["repositorio"], x["mudanca"]) for x in mudancas}
    lidos, novas, feitas = {x["repositorio"] for x in execucoes}, [], []
    ultima = max((datetime.fromisoformat(x["_extraido_em"]) for x in execucoes), default=None)
    for r in REPOSITORIOS:
        desde = (ultima - FOLGA).strftime("%Y-%m-%dT%H:%M:%SZ") if ultima and r in lidos else None
        novas += [e for x in paginas(f"{r}/actions/runs", **({"created": f">={desde}"} if desde else {})) if x["status"] == "completed" and ((e := execucao(r, x))["execucao_id"], e["tentativa"]) not in ja]
        for e in [e for e in novas if e["repositorio"] == r and e["tentativa"] > 1]:
            novas += [execucao(r, x) for n in range(1, e["tentativa"]) if (e["execucao_id"], n) not in ja for x in paginas(f"{r}/actions/runs/{e['execucao_id']}/attempts/{n}")]
        feitas += [m for x in paginas(f"{r}/commits", **({"since": desde} if desde else {})) if (r, (m := mudanca(r, x))["mudanca"]) not in vistas]
    guardar("execucoes", sorted(novas, key=lambda x: (x["terminou_em"], x["execucao_id"])), agora)
    guardar("mudancas", sorted(feitas, key=lambda x: (x["feita_em"], x["mudanca"])), agora)
    print(f"{len(novas)} execuções e {len(feitas)} mudanças novas")


if __name__ == "__main__":
    principal()
