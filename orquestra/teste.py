"""Monta tudo pelo Dagster e depois refaz só uma tabela e o que depende dela."""

import dagster as dg

from orquestra.definicoes import defs


def principal() -> None:
    instancia = dg.DagsterInstance.ephemeral()
    grafo = defs.resolve_asset_graph()
    r = defs.resolve_job_def("montar_tudo").execute_in_process(instance=instancia)
    assert r.success
    feitas = {e.asset_key for e in r.get_asset_materialization_events()}
    assert feitas == grafo.materializable_asset_keys, grafo.materializable_asset_keys - feitas
    provas = r.get_asset_check_evaluations()
    assert len(provas) > 100 and all(p.passed for p in provas)

    alvo = dg.AssetKey(["bronze", "cora_transacoes"])
    parte = defs.resolve_job_def("montar_tudo").execute_in_process(instance=instancia, asset_selection=sorted(dg.AssetSelection.assets(alvo).downstream().resolve(grafo)))
    refeitas = {e.asset_key for e in parte.get_asset_materialization_events()}
    assert parte.success and alvo in refeitas and dg.AssetKey(["bronze", "monitor_eventos"]) not in refeitas
    print(f"{len(feitas)} peças e {len(provas)} conferências. Refazer uma tabela mexeu em {len(refeitas)}.")


if __name__ == "__main__":
    principal()
