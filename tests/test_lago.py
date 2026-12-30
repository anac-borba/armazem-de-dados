import time
from datetime import UTC, datetime
from pathlib import Path

import duckdb
import pytest

pytest.importorskip("pyiceberg", reason="o lago tem as próprias bibliotecas, em orquestra/requirements.txt")

from armazem import lago  # noqa: E402

VENDAS = "SELECT i AS venda_id, DATE '2026-09-10' + (i * 10)::INTEGER AS data_id, 'p' || (i % 3) AS pessoa, (i * 1.5)::DECIMAL(12, 2) AS valor, TIMESTAMPTZ '2026-09-10 23:30:00-03' AS feita_em FROM range(9) t(i)"


@pytest.fixture
def casa(tmp_path: Path):
    banco, pasta = tmp_path / "a.duckdb", tmp_path / "lago com espaço"

    def mudar(*sql: str) -> dict[str, list[str]]:
        with duckdb.connect(str(banco)) as db:
            db.execute("CREATE SCHEMA IF NOT EXISTS ouro")
            for s in sql:
                db.execute(s)
        return lago.publicar(banco, pasta)

    mudar(f"CREATE TABLE ouro.fato_venda AS {VENDAS}", "CREATE TABLE ouro.dim_loja AS SELECT 1 AS loja_id, 'Centro' AS nome")
    return mudar, pasta


def depois() -> datetime:
    time.sleep(0.02)
    agora = datetime.now(UTC)
    time.sleep(0.02)
    return agora


def test_guarda_igual_ao_banco(casa):
    _, pasta = casa
    with duckdb.connect() as db:
        db.execute("SET TimeZone = 'UTC'")
        certo = db.execute(f"SELECT * FROM ({VENDAS}) ORDER BY 1").fetchall()
    assert lago.consultar("SELECT * FROM fato_venda ORDER BY 1", lago=pasta) == certo


def test_sem_mudanca_nao_cria_versao(casa):
    mudar, pasta = casa
    assert mudar() == {}
    assert len(lago.historico("fato_venda", pasta)) == 1


def test_so_o_mes_que_mudou_e_regravado(casa):
    mudar, pasta = casa
    antes = {a for a in pasta.rglob("*.parquet")}
    assert mudar("UPDATE ouro.fato_venda SET valor = 100 WHERE venda_id = 8") == {"fato_venda": ["2026-11-01"]}
    novos = {a for a in pasta.rglob("*.parquet")} - antes
    assert len(novos) == 1 and "2026-11" in str(novos)
    assert lago.consultar("SELECT count(*), sum(valor) FROM fato_venda", lago=pasta) == [(9, 142)]


def test_mes_que_sumiu_do_banco_sai_do_lago(casa):
    mudar, pasta = casa
    assert mudar("DELETE FROM ouro.fato_venda WHERE data_id >= DATE '2026-11-01'") == {"fato_venda": ["2026-11-01"]}
    assert lago.consultar("SELECT max(data_id) < DATE '2026-11-01' FROM fato_venda", lago=pasta) == [(True,)]


def test_volta_no_tempo_ate_com_coluna_nova(casa):
    mudar, pasta = casa
    ontem = depois()
    mudar("ALTER TABLE ouro.dim_loja ADD COLUMN cidade VARCHAR DEFAULT 'Goiânia'", "UPDATE ouro.dim_loja SET nome = 'Matriz'", "UPDATE ouro.fato_venda SET valor = 0")
    assert lago.consultar("SELECT nome, cidade FROM dim_loja", lago=pasta) == [("Matriz", "Goiânia")]
    assert lago.consultar("SELECT * FROM dim_loja", ontem, pasta) == [(1, "Centro")]
    assert lago.consultar("SELECT sum(valor) FROM fato_venda", ontem, pasta) == [(54,)]
    with pytest.raises(LookupError, match="não existia"):
        lago.consultar("SELECT 1 FROM dim_loja", datetime(2020, 1, 1, tzinfo=UTC), pasta)


def test_coluna_retirada_sai(casa):
    mudar, pasta = casa
    mudar("ALTER TABLE ouro.dim_loja DROP COLUMN nome")
    assert lago.consultar("SELECT * FROM dim_loja", lago=pasta) == [(1,)]


def test_esquecer_apaga_tambem_do_historico_e_do_disco(casa):
    mudar, pasta = casa
    mudar("UPDATE ouro.fato_venda SET valor = valor + 1")
    antes = depois()
    assert lago.esquecer("p1", pasta) == {"fato_venda": 3}
    assert lago.consultar("SELECT DISTINCT pessoa FROM fato_venda ORDER BY 1", lago=pasta) == [("p0",), ("p2",)]
    with pytest.raises(LookupError):
        lago.consultar("SELECT 1 FROM fato_venda", antes, pasta)
    with duckdb.connect() as db:
        arquivos = [str(a) for a in pasta.rglob("*venda*/**/*.parquet")]
        assert arquivos and db.execute("SELECT count(*) FROM read_parquet(?) WHERE pessoa = 'p1'", [arquivos]).fetchone() == (0,)
    assert lago.consultar("SELECT count(*) FROM dim_loja", lago=pasta) == [(1,)]
    mudar("DELETE FROM ouro.fato_venda WHERE pessoa = 'p1'")
    assert lago.consultar("SELECT count(*) FROM fato_venda", lago=pasta) == [(6,)]


def test_limpar_joga_fora_so_o_velho(casa):
    mudar, pasta = casa
    mudar("UPDATE ouro.fato_venda SET valor = 0")
    cedo = datetime(2020, 1, 1, tzinfo=UTC)
    assert lago.limpar(pasta, cedo) == 0
    assert len(list(pasta.rglob("*venda*/**/*.parquet"))) == 6
    assert lago.limpar(pasta, depois()) > 0
    assert len(list(pasta.rglob("*venda*/**/*.parquet"))) == 3
    assert lago.consultar("SELECT count(*), sum(valor) FROM fato_venda", lago=pasta) == [(9, 0)]
