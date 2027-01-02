import json

import duckdb
import pytest

from armazem.anatel import carregar, contrato, montar
from armazem.carregar import ContratoQuebrado
from armazem.contratos import RAIZ
from armazem.plantar import trocar
from armazem.publicar_base import escrever
from fontes.populacao import ler
from painel.mudancas import fora_do_costume
from painel.reclamacoes import marca, menos_meses

BASE = {"extraido_em": "2026-12-10", "quantidade": "2", "ano": "2020", "mes": "1", "uf": "GO", "cidade": "Goiânia", "municipio": "5208707", "canal": "Call center", "condicao": "Nova",
        "tipo": "Reclamação", "servico": "SCM", "empresa": "OI", "assunto": "Cobrança", "problema": "Cobrança após cancelamento"}


def guardar(pasta, nome, linhas):
    pasta.mkdir(exist_ok=True)
    (pasta / "x.json").write_text(json.dumps(linhas))
    campos = ", ".join(f"{c}: 'VARCHAR'" for c in linhas[0])
    duckdb.execute(f"COPY (SELECT * FROM read_json('{pasta}/x.json', columns = {{{campos}}})) TO '{pasta}/{nome}.parquet'")
    (pasta / "x.json").unlink()


@pytest.fixture
def chegada(tmp_path):
    guardar(tmp_path / "c", "antiga", [{**BASE, "ano": "2019", "mes": "12", "empresa": "NET"}, {**BASE, "quantidade": "9"}])
    guardar(tmp_path / "c", "atual", [BASE, {**BASE, "mes": "2", "municipio": "       ", "empresa": "NET FµCIL TELECOMUNICA€åES", "condicao": "Reaberta"}, {**BASE, "mes": "13"}, {**BASE, "quantidade": "muitas"}, {**BASE, "ano": "2027"}])
    return tmp_path / "c"


def test_do_arquivo_ao_modelo_estrela(chegada, tmp_path):
    assert carregar(tmp_path / "a.duckdb", chegada) == (4, 3)
    assert montar(tmp_path / "a.duckdb", tmp_path / "alvo") != 0
    assert carregar(tmp_path / "a.duckdb", chegada, onde="mes <> '13' AND quantidade <> 'muitas' AND ano <> '2027'") == (4, 0)
    assert montar(tmp_path / "a.duckdb", tmp_path / "alvo") == 0
    with duckdb.connect(str(tmp_path / "a.duckdb"), read_only=True) as db:
        assert db.execute("SELECT strftime(mes_id, '%Y-%m'), e.nome, m.nome, quantidade FROM ouro.fato_reclamacao JOIN ouro.dim_empresa e USING (empresa_id) JOIN ouro.dim_municipio m USING (municipio_id) ORDER BY 1").fetchall() == [
            ("2019-12", "CLARO", "Goiânia", 2), ("2020-01", "OI", "Goiânia", 2), ("2020-02", "NET FÁCIL TELECOMUNICAÇÕES", "Goiânia", 2)]


def test_motivos_da_quarentena(chegada, tmp_path):
    carregar(tmp_path / "a.duckdb", chegada)
    with duckdb.connect(str(tmp_path / "a.duckdb"), read_only=True) as db:
        assert sorted(m for (m,) in db.execute("SELECT _motivo FROM bronze.anatel_quarentena").fetchall()) == ["mês depois da leitura", "mês que não existe", "sem quantidade"]


def test_campo_novo_interrompe_a_carga(tmp_path):
    guardar(tmp_path / "c", "atual", [{**BASE, "protocolo": "1"}])
    with pytest.raises(ContratoQuebrado, match="protocolo"):
        carregar(tmp_path / "a.duckdb", tmp_path / "c")


def test_a_base_nao_tem_dado_de_quem_reclamou():
    assert not [c for c, d in contrato().campos.items() if d.get("sensibilidade")]


def test_meses_e_nomes():
    from datetime import date

    assert menos_meses(date(2026, 11, 1), 11) == date(2025, 12, 1)
    assert menos_meses(date(2026, 1, 1), 1) == date(2025, 12, 1)
    assert [marca(x) for x in ("TIM", "GIGA+", "BLINK TELECOM")] == ["TIM", "GIGA+", "Blink Telecom"]


def test_erro_de_digitacao_sempre_muda_o_nome():
    assert all(trocar(t, s / 50) != t for t in ("Goiânia", "ALARES", "Cobrança após cancelamento") for s in range(50))


def test_conferencias_nao_pioraram():
    r = json.loads((RAIZ / "docs/plantados.json").read_text())
    assert r["total"]["historico"] >= 78 and r["falsos"]["historico"] / r["linhas"] <= 0.0015
    assert json.loads((RAIZ / "docs/mutacoes-anatel.json").read_text())["nota"] >= 90


def test_mes_curto_nao_parece_queda():
    assert not fora_do_costume([31_000] * 12 + [28_000], [31] * 12 + [28])[0]
    longe, costume = fora_do_costume([3_000 + i % 3 * 10 for i in range(12)] + [4_500], [30] * 13)
    assert longe and 3_000 <= costume <= 3_020
    assert not fora_do_costume([30] * 12 + [90], [30] * 13)[0]


def test_populacao_do_ibge():
    serie = lambda i, v: {"localidade": {"id": i}, "serie": {"2026": v}}
    assert ler(json.dumps([{"resultados": [{"series": [serie("5208707", "1500000"), serie("1", "...")]}]}])) == [("5208707", 2026, 1500000)]


def test_base_limpa_num_arquivo_so(chegada, tmp_path):
    carregar(tmp_path / "a.duckdb", chegada, onde="mes <> '13' AND quantidade <> 'muitas' AND ano <> '2027'")
    assert montar(tmp_path / "a.duckdb", tmp_path / "alvo") == 0
    assert escrever(tmp_path / "a.duckdb", tmp_path / "limpa.parquet") == (3, 6)
    assert duckdb.execute(f"SELECT DISTINCT municipio_codigo, tema FROM '{tmp_path}/limpa.parquet'").fetchall() == [("5208707", "Cobrança")]
