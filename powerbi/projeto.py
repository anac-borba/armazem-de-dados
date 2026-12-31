"""Gera o projeto do Power BI (.pbip) pronto para abrir: tabelas, ligações, medidas e uma página por painel."""

from __future__ import annotations

import csv
import json
import re
import shutil
import uuid
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parent.parent
SAIDA = RAIZ / "dados/powerbi"
DADOS = "https://anac-borba.github.io/armazem-de-dados/consultar/dados/"
TIPOS = {"BIGINT": ("int64", "Int64.Type"), "INTEGER": ("int64", "Int64.Type"), "DOUBLE": ("double", "type number"), "DATE": ("dateTime", "type date"), "BOOLEAN": ("boolean", "type logical")}
PAGINAS = {"saude": "Saúde dos sites", "atendimento": "Atendimento", "financas": "Finanças", "operacao": "Operação", "seguranca": "Segurança", "entregas": "Entregas"}
QUEBRA = {"saude": ("dim_projeto", "nome"), "atendimento": ("dim_modulo", "nome"), "financas": ("dim_estabelecimento", "categoria"), "operacao": ("dim_maquina", "maquina"), "seguranca": ("dim_regra", "nome"), "entregas": ("dim_repositorio", "nome")}
ESQUEMAS = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition"


def marca(*partes: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "/".join((DADOS, *partes))))


def tipo(sql: str) -> tuple[str, str]:
    if sql.startswith("DECIMAL"):
        return "decimal", "Currency.Type"
    if sql.startswith("TIMESTAMP"):
        return "dateTime", "type datetime"
    return TIPOS.get(sql, ("string", "type text"))


def recuar(texto: str, tabs: int) -> str:
    return "\n".join("\t" * tabs + linha if linha.strip() else "" for linha in texto.splitlines())


def formato(m: dict) -> str:
    casas = m.get("casas", 0)
    numero = "#,0" + ("." + "0" * casas if casas else "")
    return {"%": f'{numero}"%"', "R$": f'"R$ "{numero}', " min": f'{numero}" min"'}.get(m.get("unidade", ""), numero)


def tabela(m: dict, medidas: list[dict]) -> str:
    nome, partes = m["name"], [f"/// {m['description']}\ntable {m['name']}\n\tlineageTag: {marca(m['name'])}"]
    if nome == "dim_data":
        partes[0] += "\n\tdataCategory: Time"
    for x in medidas:
        partes.append(f"\t/// {x['definicao']}\n\tmeasure '{x['nome']}' =\n{recuar(x['dax'], 3)}\n\t\tformatString: {formato(x)}\n\t\tlineageTag: {marca(nome, x['nome'])}")
    for c in m["columns"]:
        t, _ = tipo(c["data_type"])
        linhas = [f"\t/// {c['description']}", f"\tcolumn {c['name']}", f"\t\tdataType: {t}"]
        if nome == "dim_data" and c["name"] == "data_id":
            linhas.append("\t\tisKey")
        if t == "dateTime":
            linhas.append("\t\tformatString: " + ("Short Date" if c["data_type"] == "DATE" else "General Date"))
        linhas += [f"\t\tlineageTag: {marca(nome, c['name'], 'coluna')}", "\t\tsummarizeBy: none", f"\t\tsourceColumn: {c['name']}"]
        partes.append("\n".join(linhas))
    tipos = ", ".join(f'{{"{c["name"]}", {tipo(c["data_type"])[1]}}}' for c in m["columns"])
    fonte = f"""let
    Arquivo = Csv.Document(Web.Contents(Endereco, [RelativePath = "{nome}.csv"]), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Cabecalho = Table.PromoteHeaders(Arquivo, [PromoteAllScalars = true]),
    Vazios = Table.ReplaceValue(Cabecalho, "", null, Replacer.ReplaceValue, Table.ColumnNames(Cabecalho)),
    Tipos = Table.TransformColumnTypes(Vazios, {{{tipos}}}, "en-US")
in
    Tipos"""
    partes.append(f"\tpartition {nome} = m\n\t\tmode: import\n\t\tsource =\n{recuar(fonte, 4)}")
    return "\n\n".join(partes) + "\n"


def campo(tipo_campo: str, entidade: str, nome: str) -> dict:
    return {"field": {tipo_campo: {"Expression": {"SourceRef": {"Entity": entidade}}, "Property": nome}}, "queryRef": f"{entidade}.{nome}", "nativeQueryRef": nome}


def visual(pagina: str, nome: str, tipo_visual: str, papeis: dict[str, list[dict]], x: int, y: int, larg: int, alt: int, ordem: int) -> dict:
    return {
        "$schema": f"{ESQUEMAS}/visualContainer/1.0.0/schema.json", "name": marca(pagina, nome).replace("-", "")[:20],
        "position": {"x": x, "y": y, "z": ordem, "width": larg, "height": alt, "tabOrder": ordem},
        "visual": {"visualType": tipo_visual, "query": {"queryState": {p: {"projections": campos} for p, campos in papeis.items()}}, "drillFilterOtherVisuals": True},
    }


def gravar(caminho: Path, conteudo: dict | str) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(conteudo if isinstance(conteudo, str) else json.dumps(conteudo, ensure_ascii=False, indent=2) + "\n")


def relatorio(pasta: Path, metricas: dict[str, dict]) -> int:
    gravar(pasta / "definition.pbir", {"version": "4.0", "datasetReference": {"byPath": {"path": "../Armazem.SemanticModel"}}})
    d, nomes, total = pasta / "definition", [], 0
    gravar(d / "version.json", {"$schema": f"{ESQUEMAS}/versionMetadata/1.0.0/schema.json", "version": "1.0.0"})
    tema = json.loads((SAIDA / "tema.json").read_text())
    gravar(pasta / "StaticResources/RegisteredResources/tema.json", tema)
    gravar(d / "report.json", {
        "$schema": f"{ESQUEMAS}/report/1.0.0/schema.json", "layoutOptimization": "None",
        "themeCollection": {"baseTheme": {"name": "CY24SU10", "reportVersionAtImport": "5.61", "type": "SharedResources"}, "customTheme": {"name": "tema.json", "reportVersionAtImport": "5.61", "type": "RegisteredResources"}},
        "resourcePackages": [{"name": "SharedResources", "type": "SharedResources", "items": [{"name": "CY24SU10", "path": "BaseThemes/CY24SU10.json", "type": "BaseTheme"}]},
                             {"name": "RegisteredResources", "type": "RegisteredResources", "items": [{"name": "tema.json", "path": "tema.json", "type": "CustomTheme"}]}],
    })
    for painel, titulo in PAGINAS.items():
        medidas = [m for m in metricas.values() if m["painel"] == painel]
        if not medidas:
            continue
        nome = marca(painel).replace("-", "")[:20]
        nomes.append(nome)
        gravar(d / f"pages/{nome}/page.json", {"$schema": f"{ESQUEMAS}/page/1.0.0/schema.json", "name": nome, "displayName": titulo, "displayOption": "FitToPage", "height": 720, "width": 1280})
        larg, medida = (1280 - 40 - 20 * (len(medidas) - 1)) // len(medidas), lambda m: campo("Measure", m["tabela"], m["nome"])
        visuais = [visual(painel, m["nome"], "card", {"Values": [medida(m)]}, 20 + i * (larg + 20), 20, larg, 130, i) for i, m in enumerate(medidas)]
        principal, (dim, rotulo), n = medidas[0], QUEBRA[painel], len(medidas)
        visuais.append(visual(painel, "por dia", "lineChart", {"Category": [campo("Column", "dim_data", "data_id")], "Y": [medida(principal)]}, 20, 170, 760, 530, n))
        visuais.append(visual(painel, "por item", "barChart", {"Category": [campo("Column", dim, rotulo)], "Y": [medida(principal)]}, 800, 170, 460, 530, n + 1))
        for v in visuais:
            gravar(d / f"pages/{nome}/visuals/{v['name']}/visual.json", v)
        total += len(visuais)
    gravar(d / "pages/pages.json", {"$schema": f"{ESQUEMAS}/pagesMetadata/1.0.0/schema.json", "pageOrder": nomes, "activePageName": nomes[0]})
    return total


def principal() -> None:
    modelos = yaml.safe_load((RAIZ / "transformacao/models/ouro/ouro.yml").read_text())["models"]
    metricas = yaml.safe_load((RAIZ / "painel/metricas.yml").read_text())
    colunas = {(m["name"], c["name"]) for m in modelos for c in m["columns"]}
    assert set(QUEBRA.values()) <= colunas
    projeto = SAIDA / "projeto"
    shutil.rmtree(projeto, ignore_errors=True)
    modelo = projeto / "Armazem.SemanticModel"
    gravar(projeto / "Armazem.pbip", {"version": "1.0", "artifacts": [{"report": {"path": "Armazem.Report"}}], "settings": {"enableAutoRecovery": True}})
    gravar(modelo / "definition.pbism", {"version": "4.0", "settings": {}})
    d = modelo / "definition"
    gravar(d / "database.tmdl", "database\n\tcompatibilityLevel: 1600\n")
    gravar(d / "model.tmdl", "model Model\n\tculture: pt-BR\n\tdefaultPowerBIDataSourceVersion: powerBI_V3\n\tsourceQueryCulture: pt-BR\n\n\tannotation __PBI_TimeIntelligenceEnabled = 0\n\n" + "\n".join(f"ref table {m['name']}" for m in modelos) + "\n")
    gravar(d / "expressions.tmdl", f'expression Endereco = "{DADOS}" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]\n\tlineageTag: {marca("Endereco")}\n')
    for m in modelos:
        gravar(d / f"tables/{m['name']}.tmdl", tabela(m, [x for x in metricas.values() if x["tabela"] == m["name"]]))
    ligacoes = []
    with (SAIDA / "relacoes.csv").open(newline="") as f:
        for r in csv.DictReader(f):
            ativa = "" if r["situacao"] == "ativa" else "\tisActive: false\n"
            ligacoes.append(f"relationship {marca(r['fato'], r['coluna'], r['dimensao'])}\n{ativa}\tfromColumn: {r['fato']}.{r['coluna']}\n\ttoColumn: {r['dimensao']}.{r['chave']}\n")
    gravar(d / "relationships.tmdl", "\n".join(ligacoes))
    visuais = relatorio(projeto / "Armazem.Report", metricas)
    assert all(re.fullmatch(r"[\w ãáàâéêíóôõúç]+", m["nome"], re.I) for m in metricas.values())
    print(f"projeto do Power BI com {len(modelos)} tabelas, {len(ligacoes)} ligações, {len(metricas)} medidas e {visuais} gráficos")


if __name__ == "__main__":
    principal()
