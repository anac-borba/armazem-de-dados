#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p .externo
node -e 'for (const [r, v] of Object.entries(require("./fontes/versoes.json"))) console.log(r, v)' | while read -r repo versao; do
  destino=".externo/$repo"
  [ -L "$destino" ] && continue
  if [ ! -d "$destino/.git" ]; then git init -q "$destino"; git -C "$destino" remote add origin "https://github.com/anac-borba/$repo.git"; fi
  git -C "$destino" fetch -q --depth 1 origin "$versao"
  git -C "$destino" checkout -q "$versao"
  echo "$repo em ${versao:0:7}"
done
