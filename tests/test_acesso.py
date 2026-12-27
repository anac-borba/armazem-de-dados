import json

import duckdb
import pytest

from armazem.acesso import Negada, conferir, consultar, perfis
from armazem.contratos import RAIZ


@pytest.fixture
def porta(tmp_path):
    banco, trilha = tmp_path / "a.duckdb", tmp_path / "trilha.jsonl"
    with duckdb.connect(str(banco)) as db:
        db.execute("CREATE SCHEMA ouro; CREATE SCHEMA bronze")
        db.execute("CREATE TABLE ouro.fato_transacao AS SELECT 10 AS valor")
        db.execute("CREATE TABLE ouro.fato_ocorrencia AS SELECT * FROM (VALUES (1, 'ana'), (2, 'bia'), (3, 'ana')) t(evento_id, pessoa)")
        db.execute("CREATE TABLE ouro.fato_uso_guia AS SELECT 'pergunta' AS tipo, 'a1b2' AS pergunta_marca")
        db.execute("CREATE TABLE bronze.monitor_eventos AS SELECT 'ana' AS pessoa")
    return lambda sql, perfil="analise": consultar(sql, perfil, "p-09", banco, trilha), trilha


def test_perfil_ve_so_o_que_pode(porta):
    pedir, _ = porta
    assert pedir("SELECT valor FROM ouro.fato_transacao")[1] == [(10,)]
    with pytest.raises(Negada, match="atendimento não vê ouro.fato_transacao"):
        pedir("SELECT valor FROM ouro.fato_transacao", "atendimento")


@pytest.mark.parametrize("sql", [
    "WITH x AS (SELECT * FROM bronze.monitor_eventos) SELECT * FROM x",
    "SELECT (SELECT max(pessoa) FROM bronze.monitor_eventos)",
    "SELECT evento_id FROM ouro.fato_ocorrencia UNION ALL SELECT pessoa FROM BRONZE.\"monitor_eventos\"",
    "SELECT * FROM query('SELECT * FROM bronze.monitor_eventos')",
    "SELECT * FROM query_table('bronze.monitor_eventos')",
    "SELECT * FROM armazem.bronze.monitor_eventos",
    "SELECT * FROM read_text('/etc/hostname')",
    "SELECT * FROM '/etc/hostname'",
    "ATTACH '/tmp/x.duckdb' AS y",
    "COPY ouro.fato_transacao TO '/tmp/saida.csv'",
    "SELECT 1; SELECT 2",
    "SET enable_external_access = true",
])
def test_nao_da_para_contornar(porta, sql):
    pedir, trilha = porta
    with pytest.raises(Negada):
        pedir(sql)
    assert json.loads(trilha.read_text().splitlines()[-1])["resultado"] == "negada"


def test_pessoa_embaralhada_ainda_da_para_contar(porta):
    pedir, _ = porta
    uma, outra = (pedir("SELECT pessoa FROM ouro.fato_ocorrencia ORDER BY evento_id")[1] for _ in range(2))
    assert uma[0] == uma[2] != uma[1]
    assert not {("ana",), ("bia",)} & set(uma) and uma != outra


def test_coluna_escondida_nao_existe_para_o_perfil(porta):
    pedir, _ = porta
    assert pedir("SELECT * FROM ouro.fato_uso_guia", "atendimento") == (["tipo"], [("pergunta",)])
    with pytest.raises(Negada):
        pedir("SELECT pergunta_marca FROM ouro.fato_uso_guia", "atendimento")


def test_trilha_mostra_quem_mexeu(porta):
    pedir, trilha = porta
    for _ in range(3):
        pedir("SELECT valor FROM ouro.fato_transacao")
    assert conferir(trilha) is None
    linhas = trilha.read_text().splitlines()
    trilha.write_text("\n".join([linhas[0], linhas[1].replace("liberada", "negada"), linhas[2]]) + "\n")
    assert conferir(trilha) == 2
    trilha.write_text("\n".join([linhas[0], linhas[2]]) + "\n")
    assert conferir(trilha) == 2


@pytest.mark.skipif(not (RAIZ / "dados/armazem.duckdb").exists(), reason="rode ./montar.sh antes")
def test_marca_de_pessoa_nao_chega_inteira_a_quem_nao_precisa():
    with duckdb.connect(str(RAIZ / "dados/armazem.duckdb"), read_only=True) as db:
        colunas = db.execute("SELECT schema_name || '.' || table_name, column_name FROM duckdb_columns() WHERE column_name IN ('pessoa', 'pergunta_marca', 'quem')").fetchall()
    assert colunas
    for nome in ("atendimento", "analise"):
        p = perfis()[nome]
        assert [c for t, c in colunas if p.pode(t) and c not in p.esconde + p.embaralha] == []


@pytest.mark.skipif(not (RAIZ / "dados/armazem.duckdb").exists(), reason="rode ./montar.sh antes")
def test_regras_acham_todo_ataque_plantado_e_quase_nada_alem():
    gabarito = {(x["regra"], x["origem"]) for x in json.loads((RAIZ / "dados/gabarito.json").read_text())}
    with duckdb.connect(str(RAIZ / "dados/armazem.duckdb"), read_only=True) as db:
        alertas = db.execute("SELECT regra_id, origem FROM ouro.fato_alerta").fetchall()
    assert gabarito <= set(alertas)
    assert {r for r, o in alertas if o not in {x for _, x in gabarito}} <= {"rede_nova"}
