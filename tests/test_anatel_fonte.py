import duckdb
import pytest

from fontes.anatel import FormatoMudou, converter

CABECA = "DataExtracao;SOLICITAÇÕES;Ano;Mês;AnoMês;UF;Cidade;CO_MUNICIPIO;CanalEntrada;Condição;TipoAtendimento;Serviço;Marca;Assunto;Problema;Linha\n"
LINHAS = "2026-12-10;2;2026;11;2026-11;GO;Goiânia;5208707;Call center;Nova;Reclamação;SCM;OI;Cobrança;Cobrança após cancelamento;1\n2026-12-10;1;2026;2;2026-02;  ;;       ;Sei;Nova;Denúncia;SCM;OI;Cobrança;Outros;2\n"


def test_guarda_o_que_veio_sem_corrigir(tmp_path):
    (tmp_path / "a.csv").write_text("\ufeff" + CABECA + LINHAS)
    r = converter(tmp_path / "a.csv", tmp_path / "a.parquet")
    assert (r["linhas"], r["reclamacoes"], r["ultimo_mes"]) == (2, 3, 202611)
    assert duckdb.execute(f"SELECT uf, cidade, municipio FROM '{tmp_path}/a.parquet' WHERE mes = '2'").fetchone() == ("  ", None, "       ")


def test_campo_novo_para_a_carga(tmp_path):
    (tmp_path / "a.csv").write_text(CABECA.replace("Marca", "Empresa") + LINHAS)
    with pytest.raises(FormatoMudou, match="Empresa.*Marca"):
        converter(tmp_path / "a.csv", tmp_path / "a.parquet")
