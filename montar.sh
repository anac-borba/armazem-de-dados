#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
npm run -s fontes
npm run -s simular
python3 -m armazem.carregar
(cd transformacao && DBT_PROFILES_DIR=. dbt build --quiet)
python3 powerbi/preparar.py
python3 -m painel.construir
