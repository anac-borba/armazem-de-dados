"""A página de reclamações, com os dados reais da Anatel."""

from __future__ import annotations

from datetime import date
from html import escape
from pathlib import Path

import duckdb

from painel.graficos import barras, linha, mes, numero, tabela
from painel.medidor import Medidor

DICIONARIO = Path(__file__).parent / "metricas_anatel.yml"
CURTOS = {"TIM", "SKY"}


def marca(nome: str) -> str:
    return nome if nome in CURTOS or "+" in nome else " ".join(p.capitalize() for p in nome.split())


def menos_meses(d: date, n: int) -> date:
    return date((d.year * 12 + d.month - 1 - n) // 12, (d.month - 1 - n) % 12 + 1, 1)


class PorMes(Medidor):
    """Compara com os meses de antes, e não com os dias, porque a base só tem o mês."""

    def comparar(self, nome: str, inicio: date, fim: date, **filtros) -> tuple[float | None, float | None]:
        n = (fim.year - inicio.year) * 12 + fim.month - inicio.month + 1
        return self.valor(nome, inicio, fim, **filtros), self.valor(nome, menos_meses(inicio, n), menos_meses(fim, n), **filtros)


class Reclamacoes:
    def __init__(self, db: duckdb.DuckDBPyConnection):
        self.db, self.m = db, PorMes(db, DICIONARIO)
        self.fim: date = db.execute("SELECT max(mes_id) FROM ouro.dim_mes").fetchone()[0]
        self.inicio = menos_meses(self.fim, 11)
        self.antes = menos_meses(self.inicio, 12)
        db.execute("""CREATE OR REPLACE TEMP VIEW tudo AS SELECT f.mes_id, f.municipio_id, f.quantidade, e.nome AS empresa, p.tema, p.problema, c.condicao
            FROM ouro.fato_reclamacao f JOIN ouro.dim_empresa e USING (empresa_id) JOIN ouro.dim_problema p USING (problema_id) JOIN ouro.dim_contato c USING (contato_id) WHERE c.tipo = 'Reclamação'""")

    def linhas(self, sql: str, **v) -> list[dict]:
        r = self.db.execute(sql, v)
        nomes = [c[0] for c in r.description]
        return [dict(zip(nomes, x, strict=True)) for x in r.fetchall()]

    def periodos(self, campo: str, onde: str = "true") -> list[dict]:
        return self.linhas(
            f"""SELECT {campo} AS nome, coalesce(sum(quantidade) FILTER (mes_id >= $inicio), 0)::BIGINT AS agora, coalesce(sum(quantidade) FILTER (mes_id < $inicio), 0)::BIGINT AS antes,
            100.0 * sum(quantidade) FILTER (mes_id >= $inicio AND condicao = 'Reaberta') / sum(quantidade) FILTER (mes_id >= $inicio) AS reabertas
            FROM tudo WHERE mes_id >= $antes AND {onde} GROUP BY 1 ORDER BY 2 DESC""", inicio=self.inicio, antes=self.antes)

    def conclusao(self) -> tuple[str, str, str, str]:
        agora, antes = self.m.comparar("reclamacoes_cancelamento", self.inicio, self.fim)
        geral, geral_antes = self.m.comparar("reclamacoes", self.inicio, self.fim)
        mudou = "cresceram" if agora > antes else "caíram"
        return (f"Reclamações sobre cancelar {mudou} {numero(abs(100 * (agora / antes - 1)))}% em um ano", f"Dado real, da Anatel. Foram {numero(agora)} reclamações de cancelamento contra operadoras em doze meses, e {numero(antes)} nos doze anteriores. O total de reclamações mudou bem menos: {numero(100 * (geral / geral_antes - 1))}%.", "reclamacoes/", "Ver as reclamações")

    def por_habitante(self, minimo: int = 500_000) -> list[dict]:
        return self.linhas(
            """SELECT *, row_number() OVER (ORDER BY taxa DESC) AS lugar FROM (
              SELECT municipio_id, m.nome, uf, pessoas, 10000.0 * sum(quantidade) / pessoas AS taxa FROM tudo JOIN ouro.dim_municipio m USING (municipio_id)
              WHERE mes_id >= $inicio AND pessoas >= $minimo GROUP BY 1, 2, 3, 4) ORDER BY taxa DESC""", inicio=self.inicio, minimo=minimo)

    def cuidados(self) -> list[list[str]]:
        um = lambda sql: self.db.execute(sql).fetchone()[0]
        dobro = um("SELECT sum(quantidade) FROM bronze.anatel_reclamacoes WHERE _arquivo = 'antiga' AND ano * 100 + mes >= (SELECT min(ano * 100 + mes) FROM bronze.anatel_reclamacoes WHERE _arquivo = 'atual')")
        sem = um("SELECT sum(quantidade) FROM ouro.fato_reclamacao WHERE municipio_id = '0'")
        assuntos, temas = um("SELECT count(DISTINCT lower(assunto)) FROM bronze.anatel_reclamacoes"), um("SELECT count(DISTINCT tema) FROM ouro.dim_problema")
        ruins, trocadas = um("SELECT count(*) FROM bronze.anatel_quarentena"), um("SELECT count(*) FROM prata.anatel_empresas WHERE motivo = 'letras trocadas'")
        mudaram = um("SELECT count(*) FROM (SELECT municipio FROM bronze.anatel_reclamacoes WHERE municipio IS NOT NULL GROUP BY 1 HAVING count(DISTINCT lower(cidade)) > 1)")
        return [
            ["Cinco meses de 2020 estão nos dois arquivos da Anatel", f"Vale o arquivo mais novo. Somar os dois contaria {numero(dobro)} registros em dobro"],
            [f"A lista de assuntos mudou com os anos e chegou a {assuntos} nomes", f"Viraram {temas} temas, que valem de 2015 até hoje"],
            [f"{trocadas} nomes de empresa chegaram com letras trocadas, como “TELECOMUNICA€åES”", "Nome certo numa tabela de correções, com o motivo"],
            [f"{mudaram} municípios aparecem com mais de um nome", "Vale o código do IBGE, com o nome mais recente"],
            ["NET e Claro aparecem separadas até 2019", "Contam como Claro em todos os anos, como a própria Anatel faz desde 2020"],
            [f"{numero(sem)} registros não dizem de que cidade vieram", "Continuam nos totais, como “Não informado”"],
            [f"{ruins} linhas vieram sem empresa e sem serviço", "Foram para a quarentena"],
        ]

    def cidades(self) -> str:
        grandes = self.por_habitante()
        if not grandes:
            return ""
        um = lambda v: numero(v, 0)
        minha = next(c for c in grandes if c["municipio_id"] == "5208707")
        mostra = grandes[:10] if minha in grandes[:10] else [*grandes[:9], minha]
        return f"""<section><h2>Onde mais se reclama, pelo tamanho da cidade</h2><p>Reclamações para cada 10 mil moradores, em doze meses, nas {len(grandes)} cidades com mais de 500 mil pessoas. Goiânia fica em {minha["lugar"]}º lugar.</p>
{barras([(f"{c['nome']} ({c['uf']})", c["taxa"]) for c in mostra], um, {f"{minha['nome']} ({minha['uf']})"})}
<p>A população é a estimativa mais recente do IBGE. Reclamar mais também pode querer dizer que as pessoas conhecem a Anatel, e não só que o serviço é pior.</p></section>"""

    def corpo(self, cartoes: str, mudou: str) -> str:
        f = lambda v: numero(v)
        pct = lambda v: numero(v, 1, "%")
        meses = self.linhas("SELECT mes_id, sum(quantidade)::BIGINT AS n FROM tudo GROUP BY 1 ORDER BY 1")
        temas, empresas = self.periodos("tema"), self.periodos("empresa", "empresa <> 'OUTRAS EMPRESAS'")
        problemas = [p for p in self.periodos("problema") if min(p["agora"], p["antes"]) >= 5000]
        maiores = [e for e in empresas if e["agora"] >= 5000]
        sobe = sorted(problemas, key=lambda p: p["antes"] - p["agora"])[:6]
        cai = sorted(problemas, key=lambda p: p["agora"] - p["antes"])[:4]
        variou = lambda p: f'<span class="mudou {"ruim" if p["agora"] > p["antes"] else "bom"}">{"+" if p["agora"] > p["antes"] else ""}{numero(100 * (p["agora"] / p["antes"] - 1))}%</span>'
        goiania = self.periodos("empresa", "municipio_id = '5208707' AND empresa <> 'OUTRAS EMPRESAS'")[:6]
        g_temas = self.periodos("tema", "municipio_id = '5208707'")[:6]
        g = self.linhas("SELECT mes_id, sum(quantidade)::BIGINT AS n FROM tudo WHERE municipio_id = '5208707' GROUP BY 1 ORDER BY 1")
        linhas = self.db.execute("SELECT count(*) FROM bronze.anatel_reclamacoes").fetchone()[0]
        reabre = sorted(maiores, key=lambda e: -e["reabertas"])
        ate = f"{mes(f'{self.fim:%Y-%m}')}"
        return f"""<h1>Reclamações contra operadoras</h1><p class=abre>O que o Brasil reclama de celular, internet, telefone e TV, de janeiro de 2015 a {ate}. Os cartões comparam os últimos doze meses com os doze anteriores.</p>
<p class="aviso real"><strong>Dados reais.</strong> São {numero(linhas / 1e6, 1)} milhões de linhas publicadas pela <a href="https://www.gov.br/anatel/pt-br/dados/dados-abertos">Anatel</a> em dados abertos, sem nenhum dado de quem reclamou. A base se atualiza todo mês.</p>
{cartoes}
<section><h2>Mês a mês, desde 2015</h2>{linha("Reclamações por mês", [(x["mes_id"], x["n"]) for x in meses], f, mensal=True)}</section>
{mudou}
<div class=dupla><section><h2>Do que mais se reclama</h2><p>Últimos doze meses.</p>{barras([(t["nome"], t["agora"]) for t in temas if t["nome"] != "Outros" and t["agora"]], f, {temas[0]["nome"]})}</section>
<section><h2>O que mais mudou</h2><p>Os problemas que mais subiram e os que mais caíram, entre os que passam de 5 mil por ano.</p>{tabela(["Problema", "Antes", "Agora", ""], [[escape(p["nome"]), f(p["antes"]), f(p["agora"]), variou(p)] for p in [*sobe, *cai[::-1]]], True)}</section></div>
<div class=dupla><section><h2>Quem recebe mais</h2><p>Empresa com mais clientes recebe mais, então esta lista não diz quem é pior.</p>{barras([(marca(e["nome"]), e["agora"]) for e in maiores[:10]], f)}</section>
<section><h2>Quem mais deixa a pessoa sem solução</h2><p>De cada cem reclamações, quantas a pessoa reabriu. Aqui o tamanho da empresa não pesa. Entram as que passam de 5 mil em doze meses.</p>{barras([(marca(e["nome"]), e["reabertas"]) for e in reabre[:10]], pct, {marca(reabre[0]["nome"])})}</section></div>
{self.cidades()}
<section><h2>Em Goiânia</h2>{linha("Reclamações por mês em Goiânia", [(x["mes_id"], x["n"]) for x in g], f, mensal=True, alto=170)}</section>
<div class=dupla><section style=margin-top:28px><h3>Por empresa</h3>{barras([(marca(e["nome"]), e["agora"]) for e in goiania], f, {marca(goiania[0]["nome"])})}</section><section style=margin-top:28px><h3>Por tema</h3>{barras([(t["nome"], t["agora"]) for t in g_temas], f, {g_temas[0]["nome"]})}</section></div>
<section><h2>O que precisei arrumar</h2><p>Nenhum destes problemas dá erro na tela. Sem conferir, eles só deixariam o número errado.</p>{tabela(["O que veio", "O que fiz"], [[escape(a), escape(b)] for a, b in self.cuidados()], True)}
<p style=margin-top:18px>A Nio aparece a partir de 2025, quando a internet fixa da Oi mudou de dono e de nome. Por isso a queda da Oi não quer dizer que ela melhorou.</p></section>"""
