"""Escreve a base da Anatel já limpa num arquivo só, para quem quiser usar sem montar o armazém."""

from __future__ import annotations

from pathlib import Path

import duckdb

from armazem.anatel import BANCO
from fontes.anatel import CHEGADA


def escrever(banco: Path = BANCO, destino: Path = CHEGADA / "reclamacoes-limpas.parquet") -> tuple[int, int]:
    with duckdb.connect(str(banco), read_only=True) as db:
        db.execute(f"""COPY (
          SELECT f.mes_id AS mes, m.uf, nullif(f.municipio_id, '0') AS municipio_codigo, CASE WHEN f.municipio_id <> '0' THEN m.nome END AS municipio, m.pessoas AS populacao,
            e.nome AS empresa, c.servico, p.tema, p.assunto, p.problema, c.canal, c.condicao, c.tipo, f.quantidade
          FROM ouro.fato_reclamacao f JOIN ouro.dim_municipio m USING (municipio_id) JOIN ouro.dim_empresa e USING (empresa_id)
          JOIN ouro.dim_problema p USING (problema_id) JOIN ouro.dim_contato c USING (contato_id)
          ORDER BY mes, uf, municipio, empresa, tema, problema
        ) TO '{destino}' (FORMAT parquet, COMPRESSION zstd, COMPRESSION_LEVEL 15)""")
        linhas, soma = db.execute(f"SELECT count(*), sum(quantidade)::BIGINT FROM '{destino}'").fetchone()
        assert soma == db.execute("SELECT sum(quantidade)::BIGINT FROM ouro.fato_reclamacao").fetchone()[0]
    return linhas, soma


if __name__ == "__main__":
    print("{} linhas, {} registros".format(*escrever()))
