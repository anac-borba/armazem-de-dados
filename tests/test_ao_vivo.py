import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import pytest

from armazem import ao_vivo


def dado(tarefa=1, n=1, situacao="leased", **outros):
    return {"n": n, "tarefa_id": tarefa, "trabalho_id": 1, "situacao": situacao, "tentativa": 1, "maquina_id": "a", "maquina_que_falhou": None, "erro": None,
            "quadro_inicial": 1, "quadro_final": 5, "instante": "2026-12-30T12:00:00Z", **outros}  # fmt: skip


def mudanca(indice, tarefa=1, situacao="leased", epoca=1, op="put", **outros):
    m = {"indice": indice, "epoca": epoca, "op": op, "chave": f"tarefa-{tarefa}"}
    return m if op == "del" else {**m, "valor": json.dumps({"enviado_em": 1, "dado": dado(tarefa, indice, situacao, **outros)})}


@pytest.fixture
def db(tmp_path):
    with ao_vivo.abrir(tmp_path / "v.duckdb") as d:
        yield d


def estado(db):
    return dict(db.execute("SELECT tarefa_id, situacao FROM tarefas").fetchall())


def test_vale_a_ultima_mudanca_de_cada_tarefa(db):
    ao_vivo.guardar(db, 1, [mudanca(1), mudanca(2, 2), mudanca(3, situacao="done")], 3)
    assert estado(db) == {1: "done", 2: "leased"} and ao_vivo.posicao(db, 1) == 3


def test_repetir_ou_receber_fora_de_ordem_nao_muda_nada(db):
    ms = [mudanca(5, situacao="done"), mudanca(6, 2, op="del")]
    for lote in (ms, ms, [mudanca(4)], [mudanca(3, 2)]):
        ao_vivo.guardar(db, 1, lote, 6)
    assert estado(db) == {1: "done"}
    assert db.execute("SELECT count(*) FROM mudancas").fetchone() == (4,)


def test_quando_a_faixa_muda_de_grupo_vale_a_epoca_e_nao_o_indice(db):
    ao_vivo.guardar(db, 1, [mudanca(900, epoca=1)], 900)
    ao_vivo.guardar(db, 2, [mudanca(3, situacao="done", epoca=2)], 3)
    ao_vivo.guardar(db, 1, [mudanca(901, situacao="failed", epoca=1)], 901)
    assert estado(db) == {1: "done"}
    assert (ao_vivo.posicao(db, 1), ao_vivo.posicao(db, 2)) == (901, 3)


@pytest.mark.parametrize("ruim", [{"valor": "não é json"}, {"valor": "[]"}, {"valor": {"b64": "/w=="}}, {"valor": json.dumps({"dado": dado(situacao="voando")})},
                                  {"valor": json.dumps({"dado": dado(quadro_final="x")})}])  # fmt: skip
def test_valor_fora_do_contrato_vai_para_a_quarentena_e_nao_para_a_leitura(db, ruim):
    ao_vivo.guardar(db, 1, [{**mudanca(1), **ruim}, mudanca(2, 2)], 2)
    assert estado(db) == {2: "leased"} and ao_vivo.posicao(db, 1) == 2
    assert db.execute("SELECT count(*) FROM quarentena WHERE motivo <> ''").fetchone() == (1,)


def test_falha_no_meio_nao_avanca_a_posicao(db, monkeypatch):
    ao_vivo.guardar(db, 1, [mudanca(1)], 1)
    monkeypatch.setattr(ao_vivo, "motivo", lambda t: "isto não é sql (")
    with pytest.raises(Exception, match="."):
        ao_vivo.guardar(db, 1, [mudanca(2, situacao="done")], 2)
    monkeypatch.undo()
    assert ao_vivo.posicao(db, 1) == 1 and db.execute("SELECT count(*) FROM mudancas").fetchone() == (1,)
    ao_vivo.guardar(db, 1, [mudanca(2, situacao="done")], 2)
    assert estado(db) == {1: "done"}


class Falso(BaseHTTPRequestHandler):
    log: list = []
    descartadas, vivo = 0, True

    def do_GET(self):
        u = urlparse(self.path)
        if not Falso.vivo:
            self.send_error(503)
            return
        corpo, codigo = None, 200
        if u.path == "/retrato":
            finais = {}
            for m in Falso.log:
                finais[m["chave"]] = m
            corpo = {"indice": Falso.log[-1]["indice"], "dados": [{**m, "indice": Falso.log[-1]["indice"]} for m in finais.values() if m["op"] == "put"]}
        else:
            desde = int(parse_qs(u.query)["desde"][0])
            codigo, corpo = (410, "comece de um retrato") if desde < Falso.descartadas else (200, [m for m in Falso.log if m["indice"] > desde])
        dados = json.dumps(corpo).encode()
        self.send_response(codigo)
        self.send_header("Content-Length", str(len(dados)))
        self.end_headers()
        self.wfile.write(dados)

    def log_message(self, *a):
        pass


def test_quem_ficou_para_tras_parte_do_retrato_e_percebe_o_que_foi_apagado(db):
    s = ThreadingHTTPServer(("127.0.0.1", 0), Falso)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    leitor, trava = ao_vivo.Leitor(1, [f"http://127.0.0.1:{s.server_port}"]), threading.Lock()
    Falso.log, Falso.descartadas = [mudanca(1), mudanca(2, 2)], 0
    assert leitor.passo(db, trava, 0) == 2
    Falso.log += [mudanca(3, situacao="done"), mudanca(4, 2, op="del"), mudanca(5, 3)]
    Falso.descartadas = 4
    leitor.passo(db, trava, 0)
    assert estado(db) == {1: "done", 3: "leased"} and ao_vivo.posicao(db, 1) == 5
    assert leitor.passo(db, trava, 0) == 0
    s.shutdown()


def test_ler_grupos():
    assert ao_vivo.ler_grupos("1=http://a:1/,http://b:1;2=http://c:1") == {1: ["http://a:1", "http://b:1"], 2: ["http://c:1"]}
