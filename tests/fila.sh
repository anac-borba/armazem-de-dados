#!/usr/bin/env bash
# KV Raft -> Kafka -> armazém. Derruba a ponte e o destino no meio, religa e compara com a carga diária.
set -euo pipefail
cd "$(dirname "$0")/.."
KVNODE="${KVNODE:-kvnode}" KAFKA="${KAFKA:-localhost:9092}" PASTA=$(mktemp -d) NO=http://localhost:8201
trap 'fim=$?; kill -9 $(jobs -p) 2>/dev/null || true; [ $fim = 0 ] || tail -n 15 "$PASTA"/*.txt; rm -rf "$PASTA"' EXIT
"$KVNODE" -id 1 -addr :8201 -dados "$PASTA/dados" > "$PASTA/no.txt" 2>&1 &
sleep 2
rm -f dados/ao_vivo.duckdb dados/ao_vivo.duckdb.wal
publicar() { python3 -m armazem.fila publicar --kafka "$KAFKA" --grupo "1=$NO" 2>> "$PASTA/ponte.txt" & PONTE=$!; }
receber() { python3 -m armazem.fila receber --kafka "$KAFKA" >> "$PASTA/destino.txt" 2>&1 & DESTINO=$!; }
publicar; receber
python3 -m fontes.tocar --urls "$NO" --por-segundo 400 & TOCAR=$!
sleep 6; kill -9 $PONTE; echo "ponte derrubada"
sleep 2; kill -9 $DESTINO; echo "destino derrubado"; publicar
sleep 2; receber
wait $TOCAR
sleep 4; kill -9 $DESTINO $PONTE; sleep 1
python3 -m armazem.fila receber --kafka "$KAFKA" --ate-o-fim
tail -1 "$PASTA/destino.txt"; cat "$PASTA/ponte.txt"
python3 -m armazem.ao_vivo conferir
python3 - <<'P'
import duckdb
d = duckdb.connect("dados/ao_vivo.duckdb", read_only=True)
total, unicas = d.execute("SELECT (SELECT sum(proxima) FROM lido_do_kafka), (SELECT count(*) FROM mudancas)").fetchone()
print(f"{unicas} mudanças diferentes, em {total} posições do Kafka, que contam também o fim de cada transação")
P
