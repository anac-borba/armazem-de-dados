"""Confere cada arquivo das telas contra o esquema que a Microsoft publica."""

import json
import sys
from functools import cache
from pathlib import Path
from urllib.parse import urljoin
from urllib.request import urlopen

from jsonschema import Draft7Validator
from referencing import Registry, Resource


@cache
def buscar(endereco: str) -> Resource:
    with urlopen(endereco, timeout=30) as r:
        return Resource.from_contents(json.load(r), default_specification=__import__("referencing.jsonschema", fromlist=["DRAFT7"]).DRAFT7)


erros = total = 0
for arquivo in sorted(Path(sys.argv[1]).rglob("*.json")):
    dados = json.loads(arquivo.read_text())
    if "$schema" not in dados:
        continue
    total += 1
    esquema = buscar(dados["$schema"]).contents
    esquema = {**esquema, "$id": urljoin(dados["$schema"], "schema.json")}
    for e in Draft7Validator(esquema, registry=Registry(retrieve=buscar)).iter_errors(dados):
        erros += 1
        print(f"{arquivo.name}: {'/'.join(map(str, e.path))}: {e.message[:200]}", file=sys.stderr)
print(f"{total} arquivos conferidos")
sys.exit(bool(erros))
