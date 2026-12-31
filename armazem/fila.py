"""O mesmo caminho ao vivo, com um Kafka no meio: um processo publica as mudanças do KV Raft e outro leva para o armazém.

O KV Raft descarta as mudanças antigas. O Kafka guarda pelo tempo que for configurado, então quem lê pode parar por dias.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error

import duckdb
from confluent_kafka import OFFSET_BEGINNING, Consumer, KafkaError, KafkaException, Producer, TopicPartition
from confluent_kafka.admin import AdminClient, NewTopic

from armazem.ao_vivo import Leitor, abrir, guardar, ler_grupos, resumo

MUDANCAS, POSICOES = "render.mudancas", "render.posicoes"
PARTICOES = 6


def criar_topicos(servidores: str) -> None:
    cliente = AdminClient({"bootstrap.servers": servidores})
    pedidos = cliente.create_topics([
        NewTopic(MUDANCAS, PARTICOES, 1, config={"retention.ms": str(7 * 24 * 3600 * 1000)}),
        NewTopic(POSICOES, 1, 1, config={"cleanup.policy": "compact"}),
    ])  # fmt: skip
    for topico, pedido in pedidos.items():
        try:
            pedido.result(30)
        except KafkaException as e:
            if e.args[0].code() != KafkaError.TOPIC_ALREADY_EXISTS:
                raise SystemExit(f"não deu para criar {topico}: {e}") from e


def leitor_do_kafka(servidores: str) -> Consumer:
    return Consumer({"bootstrap.servers": servidores, "group.id": "armazem", "enable.auto.commit": False, "isolation.level": "read_committed", "enable.partition.eof": True})


def ultima_posicao(servidores: str, grupo: int) -> int:
    c, achada = leitor_do_kafka(servidores), 0
    c.assign([TopicPartition(POSICOES, 0, OFFSET_BEGINNING)])
    while True:
        m = c.poll(30)
        if m is None:
            raise ConnectionError("o Kafka não respondeu")
        if m.error():
            if m.error().code() == KafkaError._PARTITION_EOF:
                break
            raise KafkaException(m.error())
        if m.key() == str(grupo).encode():
            achada = int(m.value())
    c.close()
    return achada


class Ponte:
    """As mudanças e a posição entram na mesma transação do Kafka. Cair no meio não perde nem publica duas vezes."""

    def __init__(self, servidores: str, grupo: int, urls: list[str]):
        self.produtor = Producer({"bootstrap.servers": servidores, "transactional.id": f"ponte-{grupo}", "linger.ms": 5})
        self.produtor.init_transactions(30)
        self.grupo, self.leitor, self.posicao = grupo, Leitor(grupo, urls), ultima_posicao(servidores, grupo)

    def publicar(self, mudancas: list[dict], ate: int) -> None:
        self.produtor.begin_transaction()
        try:
            for m in mudancas:
                self.produtor.produce(MUDANCAS, json.dumps({"grupo": self.grupo, **m}).encode(), m["chave"].encode())
            self.produtor.produce(POSICOES, str(ate).encode(), str(self.grupo).encode())
            self.produtor.commit_transaction(30)
        except (KafkaException, BufferError):
            self.produtor.abort_transaction(30)
            raise
        self.posicao = ate

    def passo(self, esperar: int = 5) -> int:
        try:
            novas = self.leitor.pedir(f"/mudancas?desde={self.posicao}&limite=2000&esperar={esperar}")
        except urllib.error.HTTPError as e:
            if e.code != 410:
                raise
            retrato = self.leitor.pedir("/retrato")
            vivas = {"op": "retrato", "indice": retrato["indice"], "chave": f"retrato-{self.grupo}", "chaves": [m["chave"] for m in retrato["dados"]]}
            self.publicar([*retrato["dados"], vivas], retrato["indice"])
            return len(retrato["dados"])
        if novas:
            self.publicar(novas, max(m["indice"] for m in novas))
        return len(novas)

    def seguir(self) -> None:
        while True:
            try:
                self.passo()
            except (OSError, ValueError) as e:
                print(f"grupo {self.grupo}: {self.leitor.no} não respondeu ({e}); tentando outro nó", file=sys.stderr, flush=True)
                self.leitor.trocar()
                time.sleep(0.2)


def aplicar(db: duckdb.DuckDBPyConnection, mudancas: list[dict]) -> int:
    """Repetir é seguro: vale sempre a mudança de época e índice maiores. Por isso basta guardar a posição depois."""
    for grupo in sorted({m["grupo"] for m in mudancas}):
        lote = [m for m in mudancas if m["grupo"] == grupo and m["op"] != "retrato"]
        for r in (m for m in mudancas if m["grupo"] == grupo and m["op"] == "retrato"):
            vivas = set(r["chaves"])
            lote += [{"indice": r["indice"], "epoca": e, "op": "del", "chave": c} for c, e, i in db.execute("SELECT chave, epoca, indice FROM atual WHERE grupo = ? AND vive", [grupo]).fetchall() if c not in vivas and i < r["indice"]]
        if lote:
            guardar(db, grupo, lote, max(m["indice"] for m in lote))
    return len(mudancas)


class Destino:
    def __init__(self, servidores: str, db: duckdb.DuckDBPyConnection):
        self.db, self.consumidor, self.no_fim = db, leitor_do_kafka(servidores), set()
        db.execute("CREATE TABLE IF NOT EXISTS lido_do_kafka (particao INTEGER PRIMARY KEY, proxima BIGINT NOT NULL)")
        lidas = dict(db.execute("FROM lido_do_kafka").fetchall())
        self.consumidor.assign([TopicPartition(MUDANCAS, p, lidas.get(p, OFFSET_BEGINNING)) for p in range(PARTICOES)])

    def passo(self, esperar: float = 1.0) -> int:
        mudancas, proximas = [], {}
        for m in self.consumidor.consume(5000, esperar):
            if m.error():
                if m.error().code() != KafkaError._PARTITION_EOF:
                    raise KafkaException(m.error())
                self.no_fim.add(m.partition())
                continue
            self.no_fim.discard(m.partition())
            mudancas.append(json.loads(m.value()))
            proximas[m.partition()] = m.offset() + 1
        if mudancas:
            aplicar(self.db, mudancas)
            self.db.executemany("INSERT INTO lido_do_kafka VALUES (?, ?) ON CONFLICT (particao) DO UPDATE SET proxima = excluded.proxima", list(proximas.items()))
        return len(mudancas)


def principal() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("comando", choices=["publicar", "receber"])
    p.add_argument("--kafka", default="localhost:9092")
    p.add_argument("--grupo", default="1=http://localhost:8001", help="o grupo do KV Raft que esta ponte acompanha")
    p.add_argument("--ate-o-fim", action="store_true", help="para quando não houver mais nada na fila")
    a = p.parse_args()
    criar_topicos(a.kafka)
    if a.comando == "publicar":
        (numero, urls), = ler_grupos(a.grupo).items()
        Ponte(a.kafka, numero, urls).seguir()
    db, antes = abrir(), ""
    destino = Destino(a.kafka, db)
    while True:
        n = destino.passo()
        if n and (agora := resumo(db)) != antes:
            print(antes := agora, flush=True)
        if a.ate_o_fim and not n and len(destino.no_fim) == PARTICOES:
            return


if __name__ == "__main__":
    principal()
