import json
import shutil
from pathlib import Path

import duckdb
import pytest

from armazem.contratos import ler
from armazem.diferenca import comparar
from armazem.odcs import contrato
from painel.medidor import Medidor


def test_odcs_valida_no_esquema_oficial_e_leva_tudo():
    jsonschema = pytest.importorskip("jsonschema")
    odcs = pytest.importorskip("open_data_contract_standard")

    esquema = json.loads((Path(odcs.__file__).parent / "schema.json").read_text())
    for c in ler()[0]:
        novo = contrato(c)
        jsonschema.validate(json.loads(json.dumps(novo)), esquema)
        for t in novo["schema"]:
            original = c["tabelas"][t["name"]]
            assert set(original["campos"]) <= {p["name"] for p in t["properties"]}
            assert [p["name"] for p in sorted((p for p in t["properties"] if p.get("primaryKey")), key=lambda p: p["primaryKeyPosition"])] == original["chave"]
            assert len(t.get("quality", [])) == len(original.get("regras", {}))


BANCO = Path("dados/armazem.duckdb")


@pytest.mark.skipif(not BANCO.exists(), reason="rode ./montar.sh antes")
def test_diferenca_aponta_so_o_que_mudou(tmp_path):
    assert "Nada." in comparar(BANCO, BANCO)
    novo = tmp_path / "novo.duckdb"
    shutil.copy(BANCO, novo)
    with duckdb.connect(str(novo)) as db:
        db.execute("UPDATE ouro.fato_transacao SET valor = valor + 10 WHERE transacao_id = (SELECT min(transacao_id) FROM ouro.fato_transacao WHERE natureza = 'gasto' AND sentido = 'saida')")
        db.execute("ALTER TABLE ouro.dim_maquina ADD COLUMN sala VARCHAR")
        db.execute("CREATE TABLE ouro.nova AS SELECT 1 AS x")
    texto = comparar(BANCO, novo)
    assert texto.count("| Gasto |") == 1 and texto.count("\n| ") == 2
    assert "`ouro.fato_transacao`: valores diferentes em `valor`" in texto
    assert "nova coluna `sala`" in texto and "**Nova tabela** `ouro.nova`" in texto
    assert texto.count("\n- ") == 3


def test_medidor_aceita_outro_dicionario(tmp_path):
    (tmp_path / "m.yml").write_text("x: {nome: X}")
    assert list(Medidor(None, tmp_path / "m.yml").metricas) == ["x"]
