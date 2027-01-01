"""O mesmo caminho do montar.sh, com cada tabela como uma peça que pode ser refeita sozinha."""

import json
import os
import shutil
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

import dagster as dg
from dagster_dbt import DbtCliResource, DbtProject, dbt_assets

from armazem import anatel
from armazem.carregar import carregar
from armazem.contratos import RAIZ, Tabela, ler
from armazem.lago import publicar
from fontes.anatel import buscar

QUARENTENA_ACEITA = 0.01
CONTRATOS, TODAS = ler()
TABELAS = [t for t in TODAS if t.banco == "armazem"]
CHEGADA = RAIZ / "dados/chegada"
REAIS = {"github", "sites"}
FONTES = list(dict.fromkeys(t.fonte for t in TABELAS))


def chave(t: Tabela) -> dg.AssetKey:
    return dg.AssetKey(["bronze", t.destino.split(".")[1]])


def rodar(*comando: str) -> None:
    subprocess.run(comando, cwd=RAIZ, check=True)


@dg.multi_asset(
    specs=[dg.AssetSpec(["chegada", f], description=f"Arquivos de {f}, do cenário simulado") for f in FONTES if f not in REAIS],
    group_name="chegada",
    retry_policy=dg.RetryPolicy(max_retries=2, delay=30),
)
def cenario() -> Iterator[dg.MaterializeResult]:
    rodar("npm", "run", "-s", "fontes")
    rodar("npm", "run", "-s", "simular")
    for f in FONTES:
        if f not in REAIS:
            yield dg.MaterializeResult(asset_key=["chegada", f], metadata={"arquivos": sum(1 for _ in (CHEGADA / f).rglob("*.jsonl"))})


def historico(fonte: str) -> dg.AssetsDefinition:
    @dg.asset(key=["chegada", fonte], group_name="chegada", description=f"Histórico real de {fonte}, guardado no repositório", deps=[["chegada", "monitor"]])
    def copiar() -> dg.MaterializeResult:
        origem = RAIZ / "historico" / fonte
        arquivos = [a for a in origem.rglob("*.jsonl")] if origem.exists() else []
        if arquivos:
            shutil.copytree(origem, CHEGADA / fonte, dirs_exist_ok=True)
        return dg.MaterializeResult(metadata={"arquivos": len(arquivos)})

    return copiar


@dg.multi_asset(
    specs=[dg.AssetSpec(chave(t), deps=[["chegada", t.fonte]], description=t.descricao) for t in TABELAS],
    check_specs=[dg.AssetCheckSpec("quarentena_baixa", asset=chave(t), description="No máximo 1% das linhas fora do contrato") for t in TABELAS],
    group_name="bronze",
    can_subset=True,
)
def bronze(context: dg.AssetExecutionContext) -> Iterator[dg.MaterializeResult]:
    pedidas = {k.path[-1] for k in context.selected_asset_keys}
    contagens = carregar(so=pedidas)
    for t in TABELAS:
        if t.destino.split(".")[1] in pedidas:
            boas, ruins, lotes = contagens[f"{t.fonte}.{t.nome}"]
            yield dg.MaterializeResult(
                asset_key=chave(t),
                metadata={"linhas novas": boas, "em quarentena": ruins, "lotes novos": lotes},
                check_results=[dg.AssetCheckResult(asset_key=chave(t), check_name="quarentena_baixa", passed=ruins <= QUARENTENA_ACEITA * max(boas + ruins, 1), metadata={"em quarentena": ruins})],
            )


dbt = DbtProject(project_dir=RAIZ / "transformacao", profiles_dir=RAIZ / "transformacao")
dbt.prepare_if_dev()
if not dbt.manifest_path.exists():
    dbt.preparer.prepare(dbt)


def guardar_resultados(novos: Path) -> None:
    """Junta o resultado desta execução ao das anteriores: refazer uma tabela não apaga o que se sabe das outras."""
    destino = dbt.manifest_path.with_name("run_results.json")
    atual = json.loads(novos.read_text())
    if destino.exists():
        antigos = {r["unique_id"]: r for r in json.loads(destino.read_text())["results"]}
        atual["results"] = list((antigos | {r["unique_id"]: r for r in atual["results"]}).values())
    destino.write_text(json.dumps(atual))


@dbt_assets(manifest=dbt.manifest_path, project=dbt)
def modelo(context: dg.AssetExecutionContext, dbt: DbtCliResource) -> Iterator:
    execucao = dbt.cli(["build"], context=context)
    yield from execucao.stream()
    guardar_resultados(execucao.target_path / "run_results.json")


@dg.asset(group_name="saida", deps=[modelo], description="As tabelas do modelo estrela em Parquet, com as medidas do Power BI")
def power_bi() -> None:
    rodar(sys.executable, "powerbi/preparar.py")


@dg.asset(group_name="saida", deps=[modelo], description="O modelo estrela em Iceberg, com o histórico de cada tabela")
def lago() -> dg.MaterializeResult:
    return dg.MaterializeResult(metadata={"tabelas com versão nova": len(publicar())})


@dg.asset(group_name="anatel", description="Reclamações da Anatel, do contrato ao modelo estrela, num banco só delas")
def reclamacoes() -> dg.MaterializeResult:
    buscar()
    boas, ruins = anatel.carregar()
    if anatel.montar():
        raise RuntimeError("os testes do modelo da Anatel falharam")
    return dg.MaterializeResult(metadata={"linhas": boas, "em quarentena": ruins})


@dg.asset(group_name="saida", deps=[modelo, power_bi, reclamacoes], description="O site, em _site")
def site() -> dg.MaterializeResult:
    rodar(sys.executable, "-m", "painel.construir")
    return dg.MaterializeResult(metadata={"páginas": sum(1 for _ in (RAIZ / "_site").rglob("*.html"))})


tudo = dg.define_asset_job("montar_tudo", selection=dg.AssetSelection.all(), description="O mesmo que ./montar.sh")
defs = dg.Definitions(
    assets=[cenario, *(historico(f) for f in FONTES if f in REAIS), bronze, modelo, power_bi, lago, reclamacoes, site],
    jobs=[tudo],
    schedules=[dg.ScheduleDefinition(job=tudo, cron_schedule="43 8 * * *", execution_timezone="UTC")],
    resources={"dbt": DbtCliResource(project_dir=dbt, dbt_executable=os.environ.get("DBT", "dbt"))},
)
