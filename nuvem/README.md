# BigQuery

Leva o modelo estrela para o BigQuery e confere se cada métrica dá o mesmo número que aqui. Cabe no modo gratuito, sem cartão.

1. Entre no [BigQuery](https://console.cloud.google.com/bigquery) e crie um projeto. O modo gratuito (Sandbox) já vem ligado.
2. Clique no ícone do terminal, no alto da página, para abrir o Cloud Shell.
3. Rode:

```bash
git clone https://github.com/anac-borba/armazem-de-dados && cd armazem-de-dados
pip install -r requirements.txt -r requirements-extras.txt && npm install
./montar.sh
python3 -m nuvem.bigquery --projeto SEU-PROJETO
```

No fim aparece "Todas as métricas, mês a mês, deram o mesmo número". As tabelas ficam no conjunto `armazem`, e cada métrica é uma visão com nome começando em `metrica_`.

No modo gratuito, as tabelas somem em 60 dias. Para trazer de volta, rode o último comando de novo.
