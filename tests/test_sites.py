import json

import duckdb
import pytest

import fontes.sites as s
from armazem.carregar import carregar
from armazem.contratos import ler
from tests.test_armazem import dbt

PUBLICADO = "2026-12-20T10:05:00Z"


def erro(codigo: str, vezes: int, **mais) -> dict:
    return {"erro": codigo, "site": "espiral", "tipo": "TypeError", "situacao": "aberto", "vezes": vezes, "pessoas": 0, "primeira_vez_em": "2026-12-20T11:05:00.000Z",
            "ultima_vez_em": "2026-12-20T12:00:00.000Z", "resolvido_em": None, "voltou_em": None, **mais}


def resposta(dia: int, *erros: dict) -> dict:
    return {"lido_em": f"2026-12-{dia}T08:00:00.000Z", "projetos": [{"site": "espiral", "nome": "Espiral", "repositorio": "espiral", "erros": len(erros)}], "erros": list(erros)}


def test_so_guarda_o_erro_que_mudou_mas_toda_leitura_fica(monkeypatch, tmp_path):
    monkeypatch.setattr(s, "HISTORICO", tmp_path / "sites")
    assert s.principal(resposta(21, erro("a", 2))) == (1, 1)
    assert s.principal(resposta(22, erro("a", 2))) == (1, 0)
    assert s.principal(resposta(23, erro("a", 5), erro("b", 1))) == (1, 2)
    assert len(s.guardadas("leituras", s.HISTORICO)) == 3


def test_resposta_de_falha_da_funcao_nao_entra(monkeypatch, tmp_path):
    monkeypatch.setattr(s, "HISTORICO", tmp_path / "sites")
    with pytest.raises(SystemExit, match="tempo esgotado"):
        s.principal({"errorMessage": "tempo esgotado"})
    assert not s.HISTORICO.exists()


def test_o_contrato_nao_tem_lugar_para_o_texto_do_erro():
    campos = {c for t in ler()[1] if t.fonte == "sites" for c in t.campos}
    assert not campos & {"mensagem", "message", "url", "endereco", "codigo", "culprit", "pilha"}


def test_erro_novo_e_ligado_a_publicacao_do_mesmo_dia(monkeypatch, tmp_path):
    chegada = tmp_path / "c"
    monkeypatch.setattr(s, "HISTORICO", chegada / "sites")
    velho = erro("velho", 3, primeira_vez_em="2026-12-24T10:00:00.000Z", ultima_vez_em="2026-12-24T10:00:00.000Z")
    s.principal(resposta(21, erro("logo", 2)))
    s.principal(resposta(25, erro("logo", 1, ultima_vez_em="2026-12-24T12:00:00.000Z"), velho))
    execucao = {"execucao_id": 1, "tentativa": 1, "repositorio": "espiral", "fluxo": "Publicar playground", "evento": "push", "ramo": "main", "mudanca": "abcdef123", "mudanca_em": "2026-12-20T10:00:00Z",
                "comecou_em": "2026-12-20T10:01:00Z", "terminou_em": PUBLICADO, "resultado": "success"}
    mudanca = {"mudanca": "abcdef123", "repositorio": "espiral", "feita_em": "2026-12-20T10:00:00Z", "autor": "pessoa"}
    for tabela, linha in {"execucoes": execucao, "mudancas": mudanca}.items():
        pasta = chegada / "github" / tabela
        pasta.mkdir(parents=True)
        (pasta / "2026-12.jsonl").write_text(json.dumps({"_extraido_em": "2026-12-21T08:00:00Z", "_lote": "g", **linha}) + "\n")
    banco = tmp_path / "a.duckdb"
    carregar(banco, chegada)
    dbt(banco, "run", "--select", "+fato_erro_no_ar", "+fato_vigia")
    with duckdb.connect(str(banco)) as db:
        assert db.execute("SELECT erro_id, vezes, minutos_depois, entrega_id IS NOT NULL FROM ouro.fato_erro_no_ar ORDER BY 1").fetchall() == [("logo", 3, 60.0, True), ("velho", 3, None, False)]
        assert db.execute("SELECT count(*) FROM ouro.fato_vigia").fetchone()[0] == 2
