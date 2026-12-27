import json

import fontes.github as g


def rodada(n: int, tentativa: int = 1, resultado: str = "success", situacao: str = "completed") -> dict:
    return {"id": n, "run_attempt": tentativa, "name": "Testes", "event": "push", "path": ".github/workflows/testes.yml", "head_branch": "main", "head_sha": f"m{n}", "status": situacao, "conclusion": resultado,
            "head_commit": {"timestamp": "2026-12-20T10:00:00Z"}, "run_started_at": "2026-12-20T10:01:00Z", "updated_at": "2026-12-20T10:02:00Z"}


def preparar(monkeypatch, tmp_path, respostas: dict) -> list[tuple[str, dict]]:
    pedidos = []

    def paginas(caminho, **filtros):
        pedidos.append((caminho, filtros))
        yield from respostas.get(caminho, [])

    monkeypatch.setattr(g, "HISTORICO", tmp_path)
    monkeypatch.setattr(g, "REPOSITORIOS", ["cora"])
    monkeypatch.setattr(g, "paginas", paginas)
    return pedidos


def test_ler_de_novo_nao_repete_e_so_pede_o_recente(monkeypatch, tmp_path):
    pedidos = preparar(monkeypatch, tmp_path, {"cora/actions/runs": [rodada(1), rodada(2, situacao="in_progress")]})
    g.principal()
    g.principal()
    assert [x["execucao_id"] for x in g.guardadas("execucoes")] == [1]
    assert pedidos[0][1] == {} and pedidos[2][1]["created"].startswith(">=")


def test_falha_escondida_por_uma_segunda_tentativa_entra(monkeypatch, tmp_path):
    preparar(monkeypatch, tmp_path, {"cora/actions/runs": [rodada(7, 2)], "cora/actions/runs/7/attempts/1": [rodada(7, 1, "failure")]})
    g.principal()
    assert {(x["tentativa"], x["resultado"]) for x in g.guardadas("execucoes")} == {(1, "failure"), (2, "success")}


def test_texto_e_nome_de_quem_fez_a_mudanca_nao_sao_guardados(monkeypatch, tmp_path):
    preparar(monkeypatch, tmp_path, {"cora/commits": [{"sha": "abc", "author": {"type": "User"}, "commit": {"message": "segredo", "author": {"name": "Fulana", "email": "f@x.com"}, "committer": {"date": "2026-12-20T10:00:00Z"}}}]})
    g.principal()
    guardado = json.dumps(g.guardadas("mudancas"), ensure_ascii=False)
    assert "abc" in guardado
    assert not any(x in guardado for x in ("segredo", "Fulana", "f@x.com"))
