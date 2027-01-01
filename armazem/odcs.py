"""Escreve os contratos no formato aberto ODCS (Open Data Contract Standard), para outras ferramentas lerem."""

from __future__ import annotations

import sys
from pathlib import Path

import yaml

from armazem.contratos import RAIZ, ler

VERSAO = "v3.1.0"
LOGICO = {"BIGINT": "integer", "INTEGER": "integer", "DOUBLE": "number", "DATE": "date", "TIMESTAMPTZ": "timestamp"}
CADENCIA = {"uma vez por mês": (1, "month"), "de hora em hora": (1, "h"), "uma vez por dia": (1, "d"), "uma vez por semana": (7, "d")}


def tipo_logico(tipo: str) -> str:
    return LOGICO.get(tipo, "number" if tipo.startswith("DECIMAL") else "string")


def campo(nome: str, d: dict, chave: list[str]) -> dict:
    r = {"name": nome, "logicalType": tipo_logico(d["tipo"]), "physicalType": d["tipo"], "description": d["descricao"], "required": bool(d.get("obrigatorio") or nome in chave)}
    if nome in chave:
        r |= {"primaryKey": True, "primaryKeyPosition": chave.index(nome) + 1}
    if d.get("sensibilidade"):
        r["classification"] = d["sensibilidade"]
    return r


def tabela(fonte: str, nome: str, t: dict) -> dict:
    campos = dict(t["campos"])
    if "_extraido_em" in t["chave"]:
        campos["_extraido_em"] = {"tipo": "TIMESTAMPTZ", "obrigatorio": True, "descricao": "Quando a origem foi lida"}
    destino = f"bronze.{fonte}_{nome}"
    r = {
        "name": nome, "logicalType": "object", "physicalType": "table", "physicalName": destino, "description": t["descricao"], "dataGranularityDescription": f"Uma linha é {t['grao']}",
        "properties": [campo(n, d, t["chave"]) for n, d in campos.items()],
    }
    if t.get("regras"):
        r["quality"] = [{"type": "sql", "name": n, "description": f"Linhas que caem na quarentena por: {n}", "query": f"SELECT count(*) FROM {destino} WHERE NOT coalesce({sql}, true)", "mustBe": 0} for n, sql in t["regras"].items()]
    return r


def prazo(fonte: str, nome: str, guarda: str) -> dict:
    quantos, _, unidade = guarda.partition(" ")
    if quantos.isdigit() and unidade == "meses":
        return {"property": "retention", "element": nome, "value": int(quantos), "unit": "months"}
    return {"property": "retention", "element": nome, "value": guarda}


def contrato(c: dict) -> dict:
    numero, unidade = next((v for k, v in CADENCIA.items() if c["atualizacao"].startswith(k)), (None, None))
    if numero is None:
        raise ValueError(f"{c['fonte']}: não sei ler a atualização {c['atualizacao']!r}")
    return {
        "apiVersion": VERSAO, "kind": "DataContract", "id": f"armazem-de-dados.{c['fonte']}", "name": c["sistema"], "version": str(c.get("versao", "1.0.0")), "status": "active",
        "domain": "projetos-pessoais", "dataProduct": "Armazém de Dados",
        "description": {
            "purpose": "Alimentar os painéis e o modelo estrela do Armazém de Dados.",
            "usage": "Dados reais." if c.get("real") else "Dados simulados por um cenário inventado. Servem para estudar o modelo, e não para tirar conclusões.",
        },
        "schema": [tabela(c["fonte"], n, t) for n, t in c["tabelas"].items()],
        "team": {"name": "Armazém de Dados", "members": [{"username": "anac-borba", "name": c["dona"], "role": "owner"}]},
        "slaProperties": [{"property": "frequency", "value": numero, "unit": unidade, "description": f"Atualiza {c['atualizacao']}"}, *(prazo(c["fonte"], n, t["guarda"]) for n, t in c["tabelas"].items())],
        "authoritativeDefinitions": [{"url": c["repositorio"], "type": "implementation"}],
    }


def escrever(pasta: Path) -> list[Path]:
    pasta.mkdir(parents=True, exist_ok=True)
    feitos = []
    for c in ler()[0]:
        arquivo = pasta / f"{c['fonte']}.odcs.yaml"
        arquivo.write_text(yaml.safe_dump(contrato(c), allow_unicode=True, sort_keys=False, width=160))
        feitos.append(arquivo)
    return feitos


if __name__ == "__main__":
    for a in escrever(Path(sys.argv[1]) if len(sys.argv) > 1 else RAIZ / "dados/odcs"):
        print(a)
