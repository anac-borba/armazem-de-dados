"""Exporta o modelo estrela e as medidas para montar o relatório no Power BI Desktop."""

import json
import re
from pathlib import Path

import duckdb
import yaml

RAIZ = Path(__file__).resolve().parent.parent
SAIDA = RAIZ / "dados/powerbi"
TIPOS = {"BIGINT": "Int64.Type", "INTEGER": "Int64.Type", "DOUBLE": "type number", "DATE": "type date", "BOOLEAN": "type logical"}


def principal() -> None:
    SAIDA.mkdir(parents=True, exist_ok=True)
    modelos = yaml.safe_load((RAIZ / "transformacao/models/ouro/ouro.yml").read_text())["models"]
    metricas = yaml.safe_load((RAIZ / "painel/metricas.yml").read_text())
    existem = {(m["name"], c["name"]) for m in modelos for c in m["columns"]}
    relacoes, consultas = [], []
    with duckdb.connect(str(RAIZ / "dados/armazem.duckdb"), read_only=True) as db:
        for m in modelos:
            db.execute(f"COPY ouro.{m['name']} TO '{SAIDA / m['name']}.csv' (HEADER, DELIMITER ',')")
            tipos = ", ".join(f'{{"{c["name"]}", {"type number" if c["data_type"].startswith("DECIMAL") else TIPOS.get(c["data_type"], "type text")}}}' for c in m["columns"])
            consultas.append(f'// {m["name"]}\nlet\n    Arquivo = Csv.Document(File.Contents(Pasta & "\\{m["name"]}.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),\n    Cabecalho = Table.PromoteHeaders(Arquivo, [PromoteAllScalars = true]),\n    Tipos = Table.TransformColumnTypes(Cabecalho, {{{tipos}}}, "en-US")\nin\n    Tipos\n')
            for c in m["columns"]:
                for t in c.get("data_tests", []):
                    if isinstance(t, dict) and "relationships" in t and m["name"].startswith("fato_") and "dim_" in t["relationships"]["arguments"]["to"]:
                        a = t["relationships"]["arguments"]
                        destino = re.search(r"'(\w+)'", a["to"]).group(1)
                        relacoes.append((m["name"], c["name"], destino, a["field"], "inativa" if c["name"] == "resolvido_data_id" else "ativa"))
    medidas = []
    for x in metricas.values():
        for tabela, coluna in re.findall(r"(\w+)\[(\w+)\]", x["dax"]):
            assert (tabela, coluna) in existem, f"{x['nome']}: {tabela}[{coluna}] não existe no modelo"
        corpo = x["dax"].replace("\n", "\n    ")
        medidas.append(f"{x['nome']} =\n    {corpo}\n")
    (SAIDA / "medidas.dax").write_text("\n".join(medidas))
    (SAIDA / "consultas.pq").write_text("\n".join(consultas))
    (SAIDA / "relacoes.csv").write_text("fato,coluna,dimensao,chave,situacao\n" + "\n".join(",".join(r) for r in relacoes) + "\n")
    (SAIDA / "tema.json").write_text(json.dumps({"name": "Armazém de Dados", "dataColors": ["#4A43C9", "#D2600F", "#5F616E", "#12703F", "#8A6A2E", "#7E4766"], "background": "#FFFFFF", "foreground": "#16171D", "tableAccent": "#4A43C9", "good": "#12703F", "bad": "#B3311A", "neutral": "#5F616E"}, ensure_ascii=False, indent=2))
    (SAIDA / "LEIA-ME.md").write_text((RAIZ / "powerbi/README.md").read_text())
    print(f"{len(modelos)} tabelas, {len(relacoes)} relações e {len(medidas)} medidas em {SAIDA.relative_to(RAIZ)}")


if __name__ == "__main__":
    principal()
