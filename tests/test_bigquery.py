import os
import re

import pytest

pytest.importorskip("google.cloud.bigquery")
import sqlglot  # noqa: E402
from google.cloud import bigquery  # noqa: E402

from nuvem import bigquery as bq  # noqa: E402


@pytest.mark.parametrize("nome", list(bq.metricas()))
def test_metrica_vira_sql_do_bigquery(nome):
    sql = bq.mediana(bq.traduzir(bq.por_mes(bq.metricas()[nome]), "outro"))
    sqlglot.parse_one(sql, read="bigquery")
    assert "outro." in sql and "ouro." not in sql
    assert not re.search(r"\bMEDIAN|FILTER|::", sql), sql


def test_divide_por_mes_so_quando_pedem():
    fato = next(m for m in bq.modelos() if m["name"] == "fato_ocorrencia")
    assert bq.configurar(fato, False).time_partitioning is None
    assert bq.configurar(fato, True).time_partitioning.field == "data_id"
    assert bq.configurar(fato, False).clustering_fields[0] == "data_id"
    assert {tipo.field_type for tipo in bq.configurar(fato, False).schema} <= {"INT64", "INTEGER", "FLOAT64", "FLOAT", "DATE", "STRING", "TIMESTAMP", "BOOL", "BOOLEAN", "NUMERIC"}


@pytest.mark.skipif("BIGQUERY_EMULADOR" not in os.environ, reason="precisa do emulador")
def test_carga_inteira_no_emulador():
    from google.api_core.client_options import ClientOptions
    from google.auth.credentials import AnonymousCredentials

    cliente = bigquery.Client("teste", client_options=ClientOptions(api_endpoint=os.environ["BIGQUERY_EMULADOR"]), credentials=AnonymousCredentials())
    assert bq.carregar(cliente, "armazem", False) > 30_000
    assert bq.conferir(cliente, "armazem") == []
