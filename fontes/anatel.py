"""Traz as reclamações que a Anatel publica e guarda em Parquet, sem corrigir nada."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

import duckdb

from armazem.contratos import RAIZ

ORIGEM = "https://www.anatel.gov.br/dadosabertos/paineis_de_dados/consumidor/consumidor_reclamacoes.zip"
GUARDADA = "https://github.com/anac-borba/armazem-de-dados/releases/download/base-anatel"
CHEGADA = RAIZ / "dados/anatel"
ARQUIVOS = {"reclamacoes.csv": "antiga.parquet", "reclamacoes_contexto.csv": "atual.parquet"}
CAMPOS = {
    "DataExtracao": "extraido_em", "SOLICITAÇÕES": "quantidade", "Ano": "ano", "Mês": "mes", "UF": "uf", "Cidade": "cidade", "CO_MUNICIPIO": "municipio",
    "CanalEntrada": "canal", "Condição": "condicao", "TipoAtendimento": "tipo", "Serviço": "servico", "Marca": "empresa", "Assunto": "assunto", "Problema": "problema",
}
A_MAIS = {"AnoMês", "Linha"}


class FormatoMudou(Exception):
    pass


def baixar(url: str, destino: Path) -> None:
    subprocess.run(["curl", "-fsSL", "--retry", "5", "--retry-all-errors", "-o", str(destino), url], check=True)


def converter(csv: Path, parquet: Path) -> dict:
    with duckdb.connect() as db:
        db.execute(f"CREATE VIEW t AS SELECT * FROM read_csv('{csv}', delim = ';', header = true, all_varchar = true)")
        veio = {c for (c,) in db.execute("SELECT column_name FROM (DESCRIBE t)").fetchall()}
        if veio - A_MAIS != set(CAMPOS):
            raise FormatoMudou(f"{csv.name}: campos novos {sorted(veio - A_MAIS - set(CAMPOS))}, campos que faltam {sorted(set(CAMPOS) - veio)}")
        campos = ", ".join(f'"{de}" AS {para}' for de, para in CAMPOS.items())
        db.execute(f"COPY (SELECT {campos} FROM t ORDER BY ano, mes::INT, uf, cidade, empresa, assunto, problema) TO '{parquet}' (FORMAT parquet, COMPRESSION zstd, COMPRESSION_LEVEL 15)")
        linhas, reclamacoes, ultimo = db.execute(f"SELECT count(*), sum(quantidade::BIGINT), max(ano::INT * 100 + mes::INT) FROM '{parquet}'").fetchone()
        assert linhas == db.execute("SELECT count(*) FROM t").fetchone()[0]
    return {"linhas": linhas, "reclamacoes": int(reclamacoes), "ultimo_mes": ultimo, "sha256": hashlib.sha256(parquet.read_bytes()).hexdigest()}


def atualizar(pasta: Path = CHEGADA) -> dict:
    pasta.mkdir(parents=True, exist_ok=True)
    resumo = {}
    with tempfile.TemporaryDirectory() as t:
        baixar(ORIGEM, Path(t) / "base.zip")
        with zipfile.ZipFile(Path(t) / "base.zip") as z:
            nomes = {Path(n).name: n for n in z.namelist()}
            for csv, parquet in ARQUIVOS.items():
                caminho = Path(z.extract(nomes[csv], t))
                resumo[parquet] = converter(caminho, pasta / parquet)
                caminho.unlink()
    (pasta / "resumo.json").write_text(json.dumps(resumo, indent=1) + "\n")
    return resumo


def buscar(pasta: Path = CHEGADA) -> dict:
    pasta.mkdir(parents=True, exist_ok=True)
    baixar(f"{GUARDADA}/resumo.json", pasta / "resumo.json")
    resumo = json.loads((pasta / "resumo.json").read_text())
    for nome, r in resumo.items():
        arquivo = pasta / nome
        if not arquivo.exists() or hashlib.sha256(arquivo.read_bytes()).hexdigest() != r["sha256"]:
            baixar(f"{GUARDADA}/{nome}", arquivo)
            if hashlib.sha256(arquivo.read_bytes()).hexdigest() != r["sha256"]:
                raise OSError(f"{nome} chegou diferente do que foi guardado")
    baixar(f"{GUARDADA}/populacao.csv", pasta / "populacao.csv")
    return resumo


if __name__ == "__main__":
    print(json.dumps(atualizar() if "atualizar" in sys.argv else buscar(), indent=1))
