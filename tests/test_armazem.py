import json
import os
import shutil
import subprocess
from datetime import UTC, date, datetime
from pathlib import Path

import duckdb
import pytest

from armazem.carregar import ContratoQuebrado, carregar
from armazem.contratos import RAIZ, ler
from armazem.prazos import esquecer, vencer
from painel.medidor import Medidor

CHEGADA = RAIZ / "dados/chegada"
GUIA = {"_extraido_em": "2026-07-01T03:00:00.000Z", "_lote": "a", "guia_id": "g1", "titulo": "Guia", "modulo": "nf", "atualizado_em": "2026-06-01"}


def escrever(raiz: Path, linhas: list[dict], arquivo: str = "2026-07.jsonl") -> None:
    pasta = raiz / "corpora/guias"
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / arquivo).write_text("\n".join(json.dumps(x) for x in linhas) + "\n")


def dbt(banco: Path, *args: str) -> None:
    r = subprocess.run(
        ["dbt", *args, "--target-path", str(banco.parent / "alvo"), "--log-path", str(banco.parent)],
        cwd=RAIZ / "transformacao", env={**os.environ, "ARMAZEM": str(banco), "DBT_PROFILES_DIR": "."}, capture_output=True, text=True,
    )
    assert r.returncode == 0, r.stdout[-3000:]


def test_carregar_de_novo_nao_repete(tmp_path):
    escrever(tmp_path / "c", [GUIA])
    assert carregar(tmp_path / "a.duckdb", tmp_path / "c")["corpora.guias"] == (1, 0, 1)
    assert carregar(tmp_path / "a.duckdb", tmp_path / "c")["corpora.guias"] == (0, 0, 0)


def test_campo_novo_na_origem_interrompe_a_carga(tmp_path):
    escrever(tmp_path / "c", [{**GUIA, "autor": "alguém"}])
    with pytest.raises(ContratoQuebrado, match="autor"):
        carregar(tmp_path / "a.duckdb", tmp_path / "c")


def test_campo_que_sumiu_interrompe_a_carga(tmp_path):
    escrever(tmp_path / "c", [{k: v for k, v in GUIA.items() if k != "titulo"}])
    with pytest.raises(ContratoQuebrado, match="titulo"):
        carregar(tmp_path / "a.duckdb", tmp_path / "c")


def test_linha_ruim_vai_para_a_quarentena_com_o_motivo(tmp_path):
    escrever(tmp_path / "c", [GUIA, {**GUIA, "guia_id": "g2", "titulo": None}])
    assert carregar(tmp_path / "a.duckdb", tmp_path / "c")["corpora.guias"] == (1, 1, 1)
    with duckdb.connect(str(tmp_path / "a.duckdb")) as db:
        assert db.execute("SELECT motivo, linha ->> 'guia_id' FROM bronze.quarentena").fetchall() == [("sem titulo", "g2")]


def test_texto_da_pergunta_e_chave_de_acesso_ficam_na_origem():
    _, tabelas = ler()
    campos = {c for t in tabelas for c in t.campos}
    assert not campos & {"pergunta", "query", "chave", "key", "pilha", "frames", "url", "breadcrumbs"}
    pessoais = {(t.nome, c) for t in tabelas for c, d in t.campos.items() if d.get("sensibilidade")}
    assert ("eventos", "pessoa") in pessoais and ("uso", "pergunta_marca") in pessoais


@pytest.mark.skipif(not CHEGADA.exists(), reason="rode npm run simular antes")
def test_carga_aos_poucos_da_o_mesmo_que_carga_inteira(tmp_path):
    corte = datetime(2026, 10, 15).isoformat()
    metade, aos_poucos, inteira = tmp_path / "metade", tmp_path / "poucos/a.duckdb", tmp_path / "inteira/a.duckdb"
    for origem in CHEGADA.rglob("*.jsonl"):
        destino = metade / origem.relative_to(CHEGADA)
        destino.parent.mkdir(parents=True, exist_ok=True)
        unica = origem.parent.name in {"maquinas", "trabalhos"}
        with origem.open() as f, destino.open("w") as g:
            g.writelines(x for x in f if unica or json.loads(x)["_extraido_em"] < corte)
    for banco in (aos_poucos, inteira):
        banco.parent.mkdir()
    carregar(aos_poucos, metade)
    dbt(aos_poucos, "run")
    shutil.rmtree(metade)
    carregar(aos_poucos, CHEGADA)
    dbt(aos_poucos, "run")
    carregar(inteira, CHEGADA)
    dbt(inteira, "run")
    with duckdb.connect() as db:
        db.execute(f"ATTACH '{aos_poucos}' AS p (READ_ONLY)")
        db.execute(f"ATTACH '{inteira}' AS i (READ_ONLY)")
        for tabela in ("fato_ocorrencia", "fato_ciclo_erro", "fato_uso_guia", "fato_transacao", "fato_tentativa", "dim_estabelecimento", "fato_acesso", "fato_consulta", "fato_alerta"):
            quantas = db.execute(f"SELECT count(*) FROM i.ouro.{tabela}").fetchone()[0]
            diferencas = db.execute(
                f"SELECT count(*) FROM ((SELECT * FROM p.ouro.{tabela} EXCEPT ALL SELECT * FROM i.ouro.{tabela}) UNION ALL (SELECT * FROM i.ouro.{tabela} EXCEPT ALL SELECT * FROM p.ouro.{tabela}))"
            ).fetchone()[0]
            assert quantas > 0 and diferencas == 0, tabela


def evento(n: int, pessoa: str, erro: int | None = 1) -> dict:
    return {"_extraido_em": "2026-07-01T04:00:00.000Z", "_lote": "e", "evento_id": n, "erro_id": erro, "projeto_id": 1, "ocorrido_em": 1782876000000,
            "versao": "1.0.0", "navegador": "Chrome 131", "sistema": "Windows", "pessoa": pessoa, "modulo": "nf"}


def com_eventos(raiz: Path) -> Path:
    for nome, linhas in {"projetos": [{"_extraido_em": "2026-07-01T03:00:00.000Z", "_lote": "p", "projeto_id": 1, "nome": "Site", "endereco": None, "criado_em": 1}],
                         "eventos": [evento(1, "ana"), evento(2, "bia"), evento(3, "ana", None)]}.items():
        pasta = raiz / f"c/monitor/{nome}"
        pasta.mkdir(parents=True)
        (pasta / "2026-07.jsonl").write_text("\n".join(json.dumps(x) for x in linhas) + "\n")
    carregar(raiz / "a.duckdb", raiz / "c")
    return raiz / "a.duckdb"


def test_esquecer_tira_a_pessoa_ate_da_quarentena(tmp_path):
    banco = com_eventos(tmp_path)
    assert esquecer("ana", banco) == {"bronze.monitor_eventos.pessoa": 2}
    with duckdb.connect(str(banco)) as db:
        assert db.execute("SELECT count(*) FROM bronze.quarentena").fetchone()[0] == 0
        assert db.execute("SELECT pessoa FROM bronze.monitor_eventos").fetchall() == [("bia",)]


def test_prazo_do_contrato_apaga_o_que_venceu(tmp_path):
    banco = com_eventos(tmp_path)
    assert vencer(banco, datetime(2028, 6, 1, tzinfo=UTC)) == {}
    assert vencer(banco, datetime(2028, 8, 1, tzinfo=UTC)) == {"bronze.monitor_eventos": 3}


@pytest.mark.skipif(not (RAIZ / "dados/armazem.duckdb").exists(), reason="rode ./montar.sh antes")
def test_metrica_por_dimensao_soma_o_total():
    with duckdb.connect(str(RAIZ / "dados/armazem.duckdb"), read_only=True) as db:
        m, inicio, fim = Medidor(db), date(2026, 11, 26), date(2026, 12, 25)
        for metrica, dimensao in (("erros", "projeto"), ("erros", "modulo"), ("erros", "versao"), ("perguntas", "guia"), ("gasto", "categoria"), ("quadros_prontos", "maquina")):
            assert round(sum(v for _, v in m.por(metrica, dimensao, inicio, fim)), 2) == round(m.valor(metrica, inicio, fim), 2), metrica
