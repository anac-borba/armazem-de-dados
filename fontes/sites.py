"""Guarda em historico/ o que o Monitor de Erros contou nos sites no ar. Uso: python -m fontes.sites <resposta da função>"""

import json
import sys
from datetime import datetime
from pathlib import Path

from armazem.contratos import RAIZ
from fontes.github import guardadas, guardar

HISTORICO = RAIZ / "historico/sites"
CONTROLE = {"_extraido_em", "_lote"}


def principal(resposta: dict) -> tuple[int, int]:
    if not {"lido_em", "projetos", "erros"} <= set(resposta):
        raise SystemExit(f"O Monitor não respondeu como o esperado: {resposta.get('errorMessage', sorted(resposta))}")
    agora = datetime.fromisoformat(resposta["lido_em"])
    ultimos = {x["erro"]: {k: v for k, v in x.items() if k not in CONTROLE} for x in guardadas("erros", HISTORICO)}
    mudaram = sorted((e for e in resposta["erros"] if ultimos.get(e["erro"]) != e), key=lambda e: (e["site"], e["erro"]))
    guardar("leituras", resposta["projetos"], agora, HISTORICO)
    guardar("erros", mudaram, agora, HISTORICO)
    return len(resposta["projetos"]), len(mudaram)


if __name__ == "__main__":
    sites, erros = principal(json.loads(Path(sys.argv[1]).read_text()))
    print(f"{sites} sites lidos, {erros} erros novos ou com mudança")
