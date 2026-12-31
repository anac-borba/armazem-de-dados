import pytest

pytest.importorskip("confluent_kafka")
from armazem import ao_vivo, fila  # noqa: E402
from tests.test_ao_vivo import estado, mudanca  # noqa: E402


@pytest.fixture
def db(tmp_path):
    with ao_vivo.abrir(tmp_path / "v.duckdb") as d:
        yield d


def no_grupo(grupo, *mudancas):
    return [{"grupo": grupo, **m} for m in mudancas]


def test_partes_repetidas_e_trocadas_de_ordem_dao_o_mesmo_estado(db):
    todas = no_grupo(1, mudanca(1), mudanca(2, 2), mudanca(3, situacao="done"), mudanca(4, 2, op="del"))
    for lote in (todas[2:], todas[:2], todas):
        fila.aplicar(db, lote)
    assert estado(db) == {1: "done"}


def test_retrato_apaga_o_que_sumiu_sem_apagar_o_que_veio_depois(db):
    fila.aplicar(db, no_grupo(1, mudanca(1), mudanca(2, 2), mudanca(3, 3)))
    fila.aplicar(db, no_grupo(1, mudanca(12, 3, "done")))
    fila.aplicar(db, no_grupo(1, mudanca(10, 1, "done"), {"op": "retrato", "indice": 10, "chave": "retrato-1", "chaves": ["tarefa-1"]}))
    assert estado(db) == {1: "done", 3: "done"}


def test_grupos_diferentes_na_mesma_parte(db):
    fila.aplicar(db, no_grupo(1, mudanca(900, epoca=1)) + no_grupo(2, mudanca(3, situacao="done", epoca=2)))
    assert estado(db) == {1: "done"}
