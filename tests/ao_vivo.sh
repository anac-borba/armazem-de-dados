#!/usr/bin/env bash
# Liga três nós do KV Raft, repete as mudanças do Render Farm, derruba um nó no meio e compara com a carga diária.
set -euo pipefail
cd "$(dirname "$0")/.."
KVNODE="${KVNODE:-kvnode}" PASTA=$(mktemp -d) PIDS=()
trap 'kill -9 "${PIDS[@]}" 2>/dev/null || true; rm -rf "$PASTA"' EXIT
ligar() {
  local pares=""
  for i in 1 2 3; do [ "$i" = "$1" ] || pares+="$i=http://localhost:810$i,"; done
  KVRAFT_SEGREDO=teste "$KVNODE" -id "$1" -addr ":810$1" -pares "$pares" -dados "$PASTA/dados" > "$PASTA/no$1.txt" 2>&1 &
  PIDS[$1]=$!
}
for n in 1 2 3; do ligar $n; done
sleep 2
rm -f dados/ao_vivo.duckdb
NOS=http://localhost:8101,http://localhost:8102,http://localhost:8103
python3 -m armazem.ao_vivo seguir --grupos "1=$NOS" > "$PASTA/leitura.txt" 2>&1 & PIDS[4]=$!
(sleep 5; kill -9 "${PIDS[1]}") &
python3 -m fontes.tocar --urls "$NOS" --por-segundo 400
sleep 3
kill -9 "${PIDS[4]}"
tail -1 "$PASTA/leitura.txt"
python3 -m armazem.ao_vivo conferir
