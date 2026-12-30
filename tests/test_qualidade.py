import json

from armazem.duplicados import nota, pedacos, por_pedacos, simples, suspeitos
from armazem.mutar import RESULTADO as MUTACOES
from fontes.nomes_sujos import inventar
from painel.linhagem import Linhagem


def test_limpeza_tira_o_que_nao_identifica():
    assert simples("Pix enviado Uber do Brasil LTDA") == simples("UBER")
    assert simples("Ltda") != ""


def test_atalho_acha_os_mesmos_pares_que_comparar_tudo():
    textos = [simples(n) for n, _ in inventar(semente=3)][:250]
    conjuntos = [pedacos(t) for t in textos]
    for corte in (0.5, 0.68, 0.9):
        todos = {(i, j) for i in range(len(textos)) for j in range(i + 1, len(textos)) if conjuntos[i] and len(conjuntos[i] & conjuntos[j]) / len(conjuntos[i] | conjuntos[j]) >= corte}
        achados, contas = por_pedacos(textos, corte)
        assert set(achados) == todos
        assert contas < len(textos) * (len(textos) - 1) / 2


def test_nota_dos_pares():
    r = nota({(0, 1), (0, 2)}, {(0, 1), (3, 4)})
    assert (r["precisao"], r["cobertura"], r["f1"]) == (0.5, 0.5, 0.5)


def test_nomes_diferentes_nao_viram_suspeitos():
    assert suspeitos(["Uber", "Padaria do Zé", "Netflix"], 0.68) == []


def test_toda_metrica_chega_a_uma_origem():
    mapa = Linhagem()
    for chave, m in mapa.metricas.items():
        tabelas, origens = mapa.caminho(m["tabela"])
        assert origens, chave
        assert tabelas[0] == m["tabela"]
        assert all(o in mapa.sistemas for o in origens), chave


def test_nota_dos_testes_nao_caiu():
    assert json.loads(MUTACOES.read_text())["nota"] >= 90
