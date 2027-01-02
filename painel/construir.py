"""Monta o site de BI a partir do armazém: páginas estáticas, sem servidor."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import unicodedata
from collections import Counter
from datetime import date, timedelta
from html import escape
from pathlib import Path

import duckdb
import yaml

from armazem.acesso import perfis
from armazem.anatel import ALVO
from armazem.anatel import BANCO as BANCO_ANATEL
from armazem.contratos import RAIZ, ler
from armazem.duplicados import suspeitos
from armazem.odcs import escrever as escrever_odcs
from painel.graficos import barras, colunas, dia, linha, mes, numero, tabela
from painel.linhagem import Linhagem
from painel.medidor import Medidor
from painel.mudancas import mudancas
from painel.reclamacoes import DICIONARIO, Reclamacoes

AQUI, SAIDA = Path(__file__).parent, RAIZ / "_site"
MES_INTEIRO = "Janeiro Fevereiro Março Abril Maio Junho Julho Agosto Setembro Outubro Novembro Dezembro".split()
REPO = "https://github.com/anac-borba/armazem-de-dados"
MENU = [("", "Conclusões"), ("reclamacoes", "Reclamações"), ("saude", "Saúde dos sites"), ("atendimento", "Atendimento"), ("financas", "Finanças"), ("operacao", "Operação"), ("seguranca", "Segurança"), ("entregas", "Entregas"), ("qualidade", "Qualidade"), ("metricas", "Métricas"), ("consultar", "Consultar"), ("catalogo", "Catálogo"), ("arquitetura", "Arquitetura")]
CSP = "default-src 'none';style-src 'self' 'unsafe-inline';script-src 'self';connect-src https://81a0hhino9.execute-api.us-east-2.amazonaws.com;font-src 'self';img-src 'self' data:;base-uri 'none';form-action 'none'"
AVISO = "<p class=aviso>Os números são simulados. Os dados saem do código de verdade dos meus projetos, rodando um cenário inventado de julho a dezembro de 2026.</p>"


def apelido(t: str) -> str:
    return re.sub(r"[^a-z0-9.]+", "-", unicodedata.normalize("NFD", t).encode("ascii", "ignore").decode().lower()).strip("-")


class Site:
    def __init__(self, db: duckdb.DuckDBPyConnection, anatel: duckdb.DuckDBPyConnection):
        self.db, self.m, self.anatel = db, Medidor(db), Reclamacoes(anatel)
        self.fim: date = db.execute("SELECT max(data_id) FROM ouro.fato_ocorrencia").fetchone()[0]
        self.inicio = self.fim - timedelta(days=29)
        self.comeco: date = db.execute("SELECT min(data_id) FROM ouro.fato_ocorrencia").fetchone()[0]

    def linhas(self, sql: str, *v) -> list[dict]:
        r = self.db.execute(sql, v)
        nomes = [c[0] for c in r.description]
        return [dict(zip(nomes, x, strict=True)) for x in r.fetchall()]

    def f(self, nome: str, medidor: Medidor | None = None):
        m = (medidor or self.m).metricas[nome]
        return lambda v, casas=m.get("casas", 0): numero(v, casas, m.get("unidade", ""))

    def pagina(self, caminho: str, titulo: str, corpo: str, resumo: str, trilha: list[tuple[str, str]] = (), csp: str = CSP, cabeca: str = "") -> None:
        pasta = SAIDA / caminho
        pasta.mkdir(parents=True, exist_ok=True)
        raiz = "../" * len(Path(caminho).parts) or "./"
        secao = caminho.split("/")[0]
        menu = "".join(f'<a href="{raiz}{c + "/" if c else ""}"{" aria-current=page" if c == secao else ""}>{n}</a>' for c, n in MENU)
        migalhas = f'<nav class=trilha aria-label="Você está em">{" / ".join(f"<a href={raiz}{c}/>{escape(n)}</a>" for c, n in trilha)} / {escape(titulo)}</nav>' if trilha else ""
        (pasta / "index.html").write_text(f"""<!doctype html>
<html lang=pt-BR><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<meta http-equiv=Content-Security-Policy content="{csp}">
<title>{escape(titulo)} · Armazém de Dados</title><meta name=description content="{escape(resumo)}"><meta name=color-scheme content="dark light">
<link rel=icon href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Cpath fill='%23e8772e' d='M4 18h6v10H4zM13 10h6v18h-6zM22 4h6v24h-6z'/%3E%3C/svg%3E">
<link rel=stylesheet href="{raiz}estilo.css"><script src="{raiz}monitor.js"></script><script defer src="{raiz}dicas.js"></script>{cabeca}</head>
<body><a class=pular href=#conteudo>Pular para o conteúdo</a><header><strong><a href="{raiz}">Armazém de Dados</a></strong><nav aria-label=Páginas>{menu}</nav></header>
<main id=conteudo>{migalhas}{corpo}</main>
<footer>Feito por <a href="https://anac-borba.github.io">Ana Clara Alcântara</a>. O código, os testes e as decisões estão no <a href="{REPO}">GitHub</a>.</footer></body></html>
""")

    def cartao(self, nome: str, raiz: str, inicio: date | None = None, fim: date | None = None, comparar: bool = True, medidor: Medidor | None = None, **filtros) -> str:
        medidor = medidor or self.m
        m = medidor.metricas[nome]
        agora, antes = medidor.comparar(nome, inicio or self.inicio, fim or self.fim, **filtros)
        f = self.f(nome, medidor)
        if not comparar:
            mudou, tom = "ainda sem período anterior completo", ""
        elif antes is None or agora is None or (antes == 0 and agora == 0):
            mudou, tom = "sem período anterior para comparar", ""
        elif abs(agora - antes) <= 0.05 * antes:
            mudou, tom = f"Ficou parecido: antes era {f(antes)}", ""
        else:
            subiu = agora > antes
            tom = "" if m["bom"] == "nenhum" else "bom" if subiu == (m["bom"] == "mais") else "ruim"
            rotulo = {"bom": "Melhorou", "ruim": "Piorou", "": "Subiu" if subiu else "Caiu"}[tom]
            mudou = f"{rotulo}: antes era {f(antes)}"
        return f'<div><dt><a href="{raiz}metricas/#{nome}">{m["nome"]}</a></dt><dd class=v>{f(agora)}</dd><dd class="mudou {tom}">{mudou}</dd></div>'

    def cartoes(self, nomes: list[str], raiz: str, **k) -> str:
        return "<dl class=cartoes>" + "".join(self.cartao(n, raiz, **k) for n in nomes) + "</dl>"

    def reclamacoes(self) -> None:
        a = self.anatel
        cartoes = self.cartoes(["reclamacoes", "reclamacoes_reabertas", "reclamacoes_cancelamento"], "../", inicio=a.inicio, fim=a.fim, medidor=a.m)
        self.pagina("reclamacoes", "Reclamações", a.corpo(cartoes, self.mudou()), "24 milhões de linhas reais da Anatel: do que o Brasil reclama, o que mais cresceu e quem mais deixa a pessoa sem solução.")

    def mudou(self) -> str:
        a = self.anatel
        achadas = mudancas(a)[:6]
        lista = "<ul>" + "".join(f"<li>{escape(m.frase())}</li>" for m in achadas) + "</ul>" if achadas else "<p>Nada saiu do costume.</p>"
        return f"<section><h2>O que mudou em {MES_INTEIRO[a.fim.month - 1].lower()}</h2><p>Comparo cada tema, empresa e problema com os doze meses anteriores. Só aparece o que fugiu do costume.</p>{lista}</section>"

    def saude(self) -> None:
        f = self.f("erros")
        versoes = self.linhas("SELECT * FROM painel.pnl_versao ORDER BY projeto_id, ordem")
        projetos = {v["projeto"]: v["projeto_id"] for v in versoes}
        por_projeto = self.m.por("erros", "projeto", self.inicio, self.fim)
        atuais = [v for v in versoes if v["atual"]]
        lenta = self.linhas("SELECT p.nome, round(median(c.horas_ate_resolver) / 24, 1) AS dias, count(*) AS n FROM ouro.fato_ciclo_erro c JOIN ouro.dim_projeto p USING (projeto_id) WHERE c.resolvido_em IS NOT NULL GROUP BY 1 ORDER BY 2 DESC")
        corpo = f"""<h1>Saúde dos sites</h1><p class=abre>Últimos 30 dias, de {dia(self.inicio)} a {dia(self.fim)}, comparados com os 30 anteriores.</p>{AVISO}
{self.cartoes(["erros", "pessoas_afetadas", "dias_ate_resolver", "erros_abertos"], "../")}
<section><h2>Erros por dia</h2><p>Os picos são versões que foram ao ar com um defeito grave.</p>{linha("Erros por dia", self.m.por_dia("erros", self.comeco, self.fim), f)}</section>
<div class=dupla><section><h2>Qual site quebra mais</h2><p>Clique no site para ver as versões dele.</p>{barras(por_projeto, f, {por_projeto[0][0]}, {n: apelido(n) + "/" for n in projetos})}</section>
<section><h2>Quanto demora para resolver</h2><p>Mediana em dias, desde julho.</p>{barras([(x["nome"], x["dias"]) for x in lenta], lambda v: numero(v, 1), {lenta[0]["nome"]})}</section></div>
<section><h2>A última versão melhorou ou piorou</h2><p>Compara os erros por dia nos sete primeiros dias de cada versão com os sete primeiros da anterior. Assim a versão nova não parece melhor só porque está há menos tempo no ar.</p>
{tabela(["Site", "Versão no ar", "Erros por dia", "Versão anterior", "Resultado"], [[f'<a href="{apelido(v["projeto"])}/">{v["projeto"]}</a>', v["versao"], numero(v["erros_por_dia"], 1), numero(v["antes"], 1), self.veredito(v)] for v in atuais], True)}</section>"""
        self.pagina("saude", "Saúde dos sites", corpo, "Qual site quebra mais, se a última versão melhorou ou piorou e quanto demora para resolver.")
        for nome, pid in projetos.items():
            self.projeto(nome, pid, [v for v in versoes if v["projeto_id"] == pid])

    def veredito(self, v: dict) -> str:
        if v["antes"] is None:
            return "Primeira versão"
        razao = (v["erros_por_dia"] + 1) / (v["antes"] + 1)
        if 0.85 <= razao <= 1.18:
            return "Ficou parecido"
        return "<span class='mudou ruim'>Piorou</span>" if razao > 1 else "<span class='mudou bom'>Melhorou</span>"

    def projeto(self, nome: str, pid: int, versoes: list[dict]) -> None:
        base, f = f"saude/{apelido(nome)}", self.f("erros")
        pior = max(versoes, key=lambda v: v["erros_por_dia"])
        cols = [(v["versao"], v["erros_por_dia"], f"Versão {v['versao']}, de {dia(v['publicada'])}\n{numero(v['erros_por_dia'], 1)} erros por dia") for v in versoes]
        sistemas = self.m.por("erros", "sistema", self.inicio, self.fim, projeto_id=pid)
        modulos = self.m.por("erros", "modulo", self.inicio, self.fim, projeto_id=pid)
        corpo = f"""<h1>{escape(nome)}</h1>{self.cartoes(["erros", "pessoas_afetadas", "erros_abertos"], "../../", projeto_id=pid)}
<section><h2>Erros por dia, por versão</h2><p>Sete primeiros dias de cada uma. A pior foi a {pior["versao"]}. Clique em uma versão para ver os erros dela.</p>
{colunas("Erros por dia", cols, lambda v: numero(v), {pior["versao"]}, links={v["versao"]: v["versao"] + "/" for v in versoes})}
{tabela(["Versão", "No ar desde", "Erros por dia", "Comparada com a anterior"], [[f'<a href="{v["versao"]}/">{v["versao"]}</a>', dia(v["publicada"]), numero(v["erros_por_dia"], 1), self.veredito(v)] for v in reversed(versoes)])}</section>
<section><h2>Erros por dia desde julho</h2><p>As linhas tracejadas marcam cada versão nova.</p>{linha("Erros por dia", self.m.por_dia("erros", self.comeco, self.fim, projeto_id=pid), f, [(v["publicada"], v["versao"]) for v in versoes])}</section>
<div class=dupla><section><h2>Em que parte do sistema</h2><p>Últimos 30 dias.</p>{barras(modulos, f)}</section><section><h2>Em que aparelho</h2><p>Últimos 30 dias.</p>{barras(sistemas, f)}</section></div>"""
        self.pagina(base, nome, corpo, f"Erros de {nome} por versão, módulo e aparelho.", [("saude", "Saúde dos sites")])
        for v in versoes:
            self.versao(nome, pid, v, base)

    def versao(self, nome: str, pid: int, v: dict, base: str) -> None:
        erros = self.linhas(
            """SELECT e.tipo, e.mensagem, m.nome AS modulo, e.situacao, e.primeira_versao = v.versao AS nasceu, count(*) AS n, count(DISTINCT o.pessoa) AS pessoas
            FROM ouro.fato_ocorrencia o JOIN ouro.dim_versao v USING (versao_id) JOIN ouro.dim_erro e ON e.erro_id = o.erro_id JOIN ouro.dim_modulo m ON m.modulo_id = o.modulo_id
            WHERE v.projeto_id = ? AND v.versao = ? GROUP BY ALL ORDER BY n DESC""", pid, v["versao"])
        novos = sum(e["nasceu"] for e in erros)
        total = sum(e["n"] for e in erros)
        corpo = f"""<h1>{escape(nome)} {v["versao"]}</h1><p class=abre>Foi ao ar em {dia(v["publicada"])}. Teve {numero(total)} {"erro" if total == 1 else "erros"} de {len(erros)} {"tipo" if len(erros) == 1 else "tipos"} e {f"{novos} {'nasceu' if novos == 1 else 'nasceram'} nela" if novos else "nenhum nasceu nela"}.</p>
<section><h2>Erros desta versão</h2>{tabela(["Erro", "Parte do sistema", "Vezes", "Pessoas", "Apareceu", "Hoje"], [[f"<code>{escape(e['tipo'])}</code><br>{escape(e['mensagem'])}", e["modulo"], numero(e["n"]), numero(e["pessoas"]), "nesta versão" if e["nasceu"] else "antes", e["situacao"]] for e in erros], True)}</section>"""
        self.pagina(f"{base}/{v['versao']}", v["versao"], corpo, f"Erros da versão {v['versao']} de {nome}.", [("saude", "Saúde dos sites"), (base, nome)])

    def guias(self) -> list[dict]:
        return self.linhas(
            """WITH p AS (SELECT guia_id, count(*) AS perguntas, avg(confianca) AS confianca FROM ouro.fato_uso_guia WHERE tipo = 'pergunta' GROUP BY 1),
            a AS (SELECT guia_id, count(*) AS notas, 100.0 * avg(CASE WHEN avaliacao = 1 THEN 1 ELSE 0 END) AS ajudou FROM ouro.fato_uso_guia WHERE tipo = 'avaliacao' GROUP BY 1)
            SELECT g.guia_id, g.titulo, m.nome AS modulo, p.*, a.* FROM ouro.dim_guia g JOIN ouro.dim_modulo m USING (modulo_id) JOIN p USING (guia_id) JOIN a USING (guia_id) WHERE notas >= 20 AND g.guia_id <> 'sem_guia' ORDER BY ajudou""")

    def atendimento(self) -> None:
        f, guias = self.f("perguntas"), self.guias()
        pct = lambda v: numero(v, 0, "%")
        modulos = self.m.por("perguntas", "modulo", self.inicio, self.fim)
        sem = [x for x in self.m.por("perguntas_sem_guia", "modulo", self.comeco, self.fim) if x[0] != "Sem módulo"]
        crises = self.linhas("SELECT * FROM painel.pnl_efeito_versao WHERE dias > 1 ORDER BY perguntas_a_mais DESC")
        maior = crises[0]
        serie = self.linhas("SELECT data_id, erros, perguntas FROM painel.pnl_modulo_dia WHERE modulo_id = ? AND data_id BETWEEN ? AND ? ORDER BY 1", maior["modulo_id"], maior["de"] - timedelta(days=14), maior["ate"] + timedelta(days=14))
        corpo = f"""<h1>Qualidade do atendimento</h1><p class=abre>Últimos 30 dias, de {dia(self.inicio)} a {dia(self.fim)}, comparados com os 30 anteriores.</p>{AVISO}
{self.cartoes(["perguntas", "respostas_que_ajudaram", "perguntas_sem_guia"], "../")}
<div class=dupla><section><h2>Áreas com mais dúvidas</h2>{barras(modulos, f, {modulos[0][0]})}</section>
<section><h2>Onde falta guia</h2><p>Parte das perguntas de cada área que a busca não soube responder, desde julho.</p>{barras(sem, pct, {sem[0][0]}, cheio=100)}</section></div>
<div class=dupla><section><h2>Guias que mais resolvem</h2>{barras([(g["titulo"], g["ajudou"]) for g in guias[::-1][:6]], pct, cheio=100)}</section>
<section><h2>Guias para reescrever primeiro</h2><p>Os que menos ajudaram quem avaliou.</p>{barras([(g["titulo"], g["ajudou"]) for g in guias[:6]], pct, {g["titulo"] for g in guias[:6]}, cheio=100)}</section></div>
<section>{tabela(["Guia", "Área", "Perguntas", "Avaliações", "Ajudaram"], [[escape(g["titulo"]), g["modulo"], f(g["perguntas"]), f(g["notas"]), pct(g["ajudou"])] for g in guias])}</section>
<section><h2>Quando o site quebra, o suporte sente</h2><p>Este gráfico só existe porque o Monitor de Erros e o Corpora usam os mesmos nomes para as partes do sistema. Em {maior["modulo"]}, de {dia(maior["de"])} a {dia(maior["ate"])}, foram {f(maior["erros"])} erros e chegaram {f(maior["perguntas_a_mais"])} perguntas a mais do que o normal.</p>
<h3>Erros por dia em {maior["modulo"]}</h3>{linha("Erros por dia", [(x["data_id"], x["erros"]) for x in serie], f, cor="b", alto=170)}
<h3>Perguntas por dia em {maior["modulo"]}</h3>{linha("Perguntas por dia", [(x["data_id"], x["perguntas"]) for x in serie], f, alto=170)}
{tabela(["Parte do sistema", "Dias", "Erros", "Perguntas", "Perguntas além do normal"], [[c["modulo"], f"{dia(c['de'])} a {dia(c['ate'])}", f(c["erros"]), f(c["perguntas"]), f(c["perguntas_a_mais"])] for c in crises], True)}
<p class=aviso>No cenário simulado eu mesma liguei os dois: cada erro gera, em média, 0,09 pergunta. O painel mostra que o armazém consegue enxergar essa ligação, e não que ela tenha sido descoberta em dados reais.</p></section>"""
        self.pagina("atendimento", "Atendimento", corpo, "Áreas com mais dúvidas, onde falta guia e quais guias resolvem mais.")

    def fora_do_padrao(self, m: str) -> list[dict]:
        return self.linhas("SELECT *, gasto - media_tres_meses AS a_mais FROM painel.pnl_gasto_mes WHERE ano_mes = ? AND abs(gasto - media_tres_meses) > 40 AND abs(gasto - media_tres_meses) > 0.25 * media_tres_meses ORDER BY abs(gasto - media_tres_meses) DESC", m)

    def previsao(self) -> tuple[list[dict], dict, float]:
        p = self.linhas("SELECT * FROM painel.pnl_previsao_mes ORDER BY ano_mes")
        fechados = [x for x in p if x["fechou"] is not None]
        return p, p[-1], sum(abs(float(x["fechou"]) - x["previsto"]) / float(x["fechou"]) for x in fechados) / len(fechados) * 100

    def financas(self) -> None:
        real = lambda v, casas=0: numero(float(v), casas, "R$")
        previsoes, atual, erro = self.previsao()
        este = atual["ano_mes"]
        gastos = self.linhas("SELECT * FROM painel.pnl_gasto_mes WHERE ano_mes = ? AND gasto > 0 ORDER BY gasto DESC", este)
        fora, ultimo = self.fora_do_padrao(este), [x for x in previsoes if x["fechou"] is not None][-1]
        corrigidos = self.linhas("""SELECT e.nome, a.categoria AS antes, e.categoria AS agora, e.vale_de FROM ouro.dim_estabelecimento e JOIN ouro.dim_estabelecimento a ON a.estabelecimento = e.estabelecimento AND a.vale_ate = e.vale_de""")
        curto = lambda v: numero(v)
        itens = [(mes(x["ano_mes"]), float(x["fechou"] or x["gasto_ate_o_dia"]), f"{mes(x['ano_mes'])}\n{'fechou em ' + real(x['fechou']) if x['fechou'] else 'até o dia ' + str(x['dia']) + ': ' + real(x['gasto_ate_o_dia'])}\nprevisto {real(x['previsto'])}") for x in previsoes]
        frase = lambda x: f"{x['categoria']}: {real(x['gasto'])} contra uma média de {real(x['media_tres_meses'])}"
        corpo = f"""<h1>Para onde vai o dinheiro</h1><p class=abre>{MES_INTEIRO[int(este[5:]) - 1]} até o dia {atual["dia"]}, com os dados fictícios da demonstração do Cora.</p><p class=aviso>Nenhum dado bancário de verdade entra neste armazém.</p>
<dl class=cartoes><div><dt><a href="../metricas/#gasto">Gasto até agora</a></dt><dd class=v>{real(atual["gasto_ate_o_dia"])}</dd><dd class=mudou>{mes(ultimo["ano_mes"]).split()[0]} tinha {real(ultimo["gasto_ate_o_dia"])} no mesmo dia</dd></div>
<div><dt>Deve fechar em</dt><dd class=v>{real(atual["previsto"])}</dd><dd class=mudou>{mes(ultimo["ano_mes"]).split()[0]} fechou em {real(ultimo["fechou"])}</dd></div>
<div><dt>Erro da previsão</dt><dd class=v>{numero(erro, 1, "%")}</dd><dd class=mudou>média de {len(previsoes) - 1} meses já fechados</dd></div></dl>
<div class=dupla><section><h2>Por categoria</h2>{barras([(x["categoria"], float(x["gasto"])) for x in gastos], real, {gastos[0]["categoria"]})}</section>
<section><h2>O que saiu do padrão</h2><p>Categorias que ficaram mais de 25% e mais de R$ 40 longe da média dos três meses anteriores.</p>{"<ul>" + "".join(f"<li>{frase(x)}</li>" for x in fora) + "</ul>" if fora else "<p>Nada fugiu do normal neste mês.</p>"}</section></div>
<section><h2>Como o mês deve fechar</h2><p>A previsão soma o que já saiu com o que costuma sair do dia {atual["dia"]} até o fim, pela média dos três meses anteriores. Para saber se ela presta, o armazém refaz a conta nos meses que já fecharam.</p>
{colunas("Gasto do mês", itens, curto, {mes(este)}, {mes(x["ano_mes"]): x["previsto"] for x in previsoes}, f"previsto no dia {atual['dia']}")}
{tabela(["Mês", f"Previsto no dia {atual['dia']}", "Fechou em", "Diferença"], [[mes(x["ano_mes"]), real(x["previsto"], 2), real(x["fechou"], 2) if x["fechou"] else "em aberto", real(float(x["fechou"]) - x["previsto"], 2) if x["fechou"] else ""] for x in previsoes])}</section>
<section><h2>Quando a categoria muda, o passado não muda</h2><p>Se um estabelecimento troca de categoria, o armazém guarda as duas, cada uma com o período em que valeu. O relatório de um mês antigo continua dando o mesmo resultado.</p>
{tabela(["Estabelecimento", "Era", "Passou a ser", "Desde"], [[escape(x["nome"]), x["antes"], x["agora"], dia(x["vale_de"])] for x in corrigidos], True)}</section>"""
        self.pagina("financas", "Finanças", corpo, "Para onde vai o dinheiro, o que saiu do padrão e como o mês deve fechar.")

    def operacao(self) -> None:
        f, pct = self.f("quadros_por_hora"), lambda v: numero(v, 1, "%")
        rende = self.m.por("quadros_por_hora", "maquina", self.inicio, self.fim)
        perde = self.m.por("tempo_perdido", "maquina", self.comeco, self.fim)
        semanas = self.linhas("""SELECT d.semana, 100.0 * coalesce(sum(segundos) FILTER (WHERE resultado = 'falhou'), 0) / sum(segundos) AS perdido FROM ouro.fato_tentativa t JOIN ouro.dim_data d USING (data_id) JOIN ouro.dim_maquina m USING (maquina_id) WHERE m.maquina = ? GROUP BY 1 ORDER BY 1""", perde[0][0])
        motivos = self.linhas("SELECT motivo, sum(segundos) / 3600 AS horas FROM ouro.fato_tentativa WHERE resultado = 'falhou' GROUP BY 1 ORDER BY 2 DESC")
        horas = sum(x["horas"] for x in motivos)
        corpo = f"""<h1>Operação do Render Farm</h1><p class=abre>Últimos 30 dias, de {dia(self.inicio)} a {dia(self.fim)}, comparados com os 30 anteriores.</p>{AVISO}
{self.cartoes(["quadros_prontos", "quadros_por_hora", "tempo_perdido"], "../")}
<div class=dupla><section><h2>Qual máquina rende mais</h2><p>Quadros por hora, nos últimos 30 dias.</p>{barras(rende, f, {rende[0][0]})}</section>
<section><h2>Quem mais perde tempo</h2><p>Parte do tempo gasta em falhas, desde julho.</p>{barras(perde, pct, {perde[0][0]})}</section></div>
<section><h2>Tempo perdido da {perde[0][0]}, por semana</h2><p>O período ruim aparece inteiro, do começo ao conserto.</p>{linha("Tempo perdido por semana", [(x["semana"], x["perdido"]) for x in semanas], lambda v: numero(v, 0, "%"), cor="b")}</section>
<section><h2>Por que as tentativas falham</h2><p>Foram {numero(horas, 1)} horas de máquina perdidas desde julho.</p>{barras([(x["motivo"], x["horas"]) for x in motivos], lambda v: numero(v, 1) + " h")}</section>"""
        self.pagina("operacao", "Operação", corpo, "Qual máquina rende mais e quanto tempo se perde com falhas.")

    def alertas(self) -> list[dict]:
        return self.linhas("SELECT a.*, r.nome, r.gravidade, r.ordem, r.o_que_fazer FROM ouro.fato_alerta a JOIN ouro.dim_regra r USING (regra_id) ORDER BY a.visto_em DESC")

    def seguranca(self) -> None:
        f, alertas = self.f("senhas_erradas"), self.alertas()
        gabarito = json.loads((RAIZ / "dados/gabarito.json").read_text())
        for g in gabarito:
            de = date.fromisoformat(g["dia"])
            g["achado"] = min((a["data_id"] for a in alertas if (a["regra_id"], a["origem"]) == (g["regra"], g["origem"]) and 0 <= (a["data_id"] - de).days <= 7), default=None)
            g["demora"] = (g["achado"] - de).days if g["achado"] else None
        origens = {g["origem"] for g in gabarito}
        falsos = [a for a in alertas if a["origem"] not in origens]
        achados = sum(g["achado"] is not None for g in gabarito)
        nomes = {r["regra_id"]: r["nome"] for r in self.linhas("SELECT * FROM ouro.dim_regra")}
        regras = self.linhas("SELECT r.*, count(a.alerta_id) AS n FROM ouro.dim_regra r LEFT JOIN ouro.fato_alerta a USING (regra_id) GROUP BY ALL ORDER BY ordem")
        tom = lambda g: f'<span class="mudou ruim">{g.capitalize()}</span>' if g in ("crítica", "alta") else g.capitalize()
        demora = lambda g: "não achou" if g["achado"] is None else "no mesmo dia" if g["demora"] == 0 else f"{g['demora']} dias depois"
        visiveis = lambda p: ", ".join(f"<code>{x}</code>" for x in p.ve) + (f"<br>menos {', '.join(f'<code>{x}</code>' for x in p.menos)}" if p.menos else "")
        codigos = lambda xs: " e ".join(f"<code>{x}</code>" for x in xs)
        cuidado = lambda p: "; ".join(x for x in (f"não vê {codigos(p.esconde)}" if p.esconde else "", f"{codigos(p.embaralha)} embaralhadas" if p.embaralha else "") if x) or "nenhum"
        corpo = f"""<h1>Segurança</h1><p class=abre>Últimos 30 dias, de {dia(self.inicio)} a {dia(self.fim)}, comparados com os 30 anteriores.</p>{AVISO}
{self.cartoes(["alertas_graves", "senhas_erradas", "consultas_negadas"], "../")}
<section><h2>Alertas do semestre</h2><p>Do mais recente para o mais antigo, com a primeira coisa a fazer.</p>
{tabela(["Dia", "Alerta", "Gravidade", "Origem", "O que fazer"], [[dia(a["data_id"]), a["nome"], tom(a["gravidade"]), f"<code>{escape(a['origem'])}</code>", escape(a["o_que_fazer"])] for a in alertas], True)}</section>
<section><h2>Senhas erradas por dia</h2><p>O pico de setembro é o ataque que o Monitor não bloqueou: 60 endereços da mesma rede, cada um com poucos erros. O Monitor olha um endereço por vez. O armazém soma a rede inteira.</p>{linha("Senhas erradas por dia", self.m.por_dia("senhas_erradas", self.comeco, self.fim), f, cor="b")}</section>
<section><h2>Dá para confiar nos alertas?</h2><p>O cenário simulado tem {len(gabarito)} ataques plantados. As regras acharam {achados} e deram {len(falsos)} alarmes falsos, os dois quando a dona do painel entrou de uma rede nova, em viagem.</p>
{tabela(["Começou em", "O que aconteceu", "Regra", "Achou"], [[dia(date.fromisoformat(g["dia"])), escape(g["o_que"]), nomes[g["regra"]], demora(g)] for g in gabarito], True)}
<p class=aviso>Eu escrevi os ataques e também as regras, então esse acerto mostra que elas funcionam como planejado, e não que pegariam qualquer invasor.</p></section>
<section><h2>As regras</h2><p>O código é o da técnica no <a href="https://attack.mitre.org/">MITRE ATT&amp;CK</a>, o catálogo público de como os ataques acontecem.</p>
{tabela(["Regra", "Quando avisa", "Técnica", "Alertas"], [[r["nome"], escape(r["quando_avisa"]), f"<code>{r['tecnica']}</code>", numero(r["n"])] for r in regras], True)}</section>
<section><h2>Quem vê o quê</h2><p>Cada perfil consulta uma cópia que só tem o que ele pode ver. O resto não existe ali, então não há como contornar com uma consulta mais esperta. Toda consulta fica registrada, inclusive a negada.</p>
{tabela(["Perfil", "Para quem", "Vê", "Cuidado"], [[p.titulo, p.quem, visiveis(p), cuidado(p)] for p in perfis().values()], True)}</section>"""
        self.pagina("seguranca", "Segurança", corpo, "Alertas de ataque, regras de detecção e controle de quem vê cada dado.")

    def periodo_real(self) -> tuple[date, date, bool]:
        """Os últimos 7 dias com dado real, e se os 7 anteriores têm movimento bastante para comparar."""
        fim = self.db.execute("SELECT max(data_id) FROM ouro.fato_execucao").fetchone()[0]
        inicio = fim - timedelta(days=6)
        antes = self.db.execute("SELECT count(*) FROM ouro.fato_entrega WHERE data_id BETWEEN ? AND ?", [inicio - timedelta(days=7), inicio - timedelta(days=1)]).fetchone()[0]
        return inicio, fim, antes >= 20

    def entregas(self) -> None:
        inicio, fim, comparar = self.periodo_real()
        lido = self.linhas("SELECT max(_extraido_em AT TIME ZONE 'UTC' - INTERVAL 3 HOUR) AS em, count(*) AS n FROM bronze.github_execucoes")[0]
        f = self.f("mudancas_com_falha")
        projetos = self.linhas("""SELECT r.nome, count(*) AS mudancas, 100.0 * avg(e.falhou::INT) AS falhas, median(e.minutos) AS minutos, count(e.publicada_em) AS publicadas
            FROM ouro.fato_entrega e JOIN ouro.dim_repositorio r USING (repositorio_id) WHERE e.data_id BETWEEN ? AND ? GROUP BY 1 ORDER BY 2 DESC, 1""", inicio, fim)
        fluxos = self.linhas("""SELECT tipo, sum(minutos) FILTER (resultado = 'passou') / 60 AS passou, coalesce(sum(minutos) FILTER (resultado = 'falhou') / 60, 0) AS falhou, count(*) FILTER (resultado <> 'cancelada') AS n,
            count(*) FILTER (resultado = 'falhou') AS falhas FROM ouro.fato_execucao WHERE data_id BETWEEN ? AND ? GROUP BY 1 ORDER BY sum(minutos) DESC""", inicio, fim)
        quebras = self.linhas("""SELECT r.nome, q.fluxo, q.data_id, q.minutos FROM ouro.fato_quebra q JOIN ouro.dim_repositorio r USING (repositorio_id) WHERE q.data_id BETWEEN ? AND ?
            ORDER BY q.minutos DESC NULLS FIRST LIMIT 8""", inicio, fim)
        tempo = lambda m: "ainda não" if m is None else f"{numero(m)} min" if m < 90 else f"{numero(m / 60, 1)} horas"
        piores = [(p["nome"], p["falhas"]) for p in sorted(projetos, key=lambda p: -p["falhas"]) if p["mudancas"] >= 5 and p["falhas"] > 0]
        desde = max(self.db.execute("SELECT min(data_id) FROM ouro.fato_entrega").fetchone()[0], fim - timedelta(days=29))
        corpo = f"""<h1>Entregas</h1><p class=abre>Quanto tempo uma mudança leva para ir ao ar, o que quebra e quanto demora para consertar. De {dia(inicio)} a {dia(fim)}, nos meus {len(projetos)} repositórios que mudaram.</p>
<p class="aviso real"><strong>Dados reais.</strong> Vêm do histórico público do GitHub, lido uma vez por dia. Última leitura: {dia(lido["em"].date())}, às {lido["em"]:%H:%M}, com {numero(lido["n"])} execuções guardadas. Quase tudo é dos últimos dias de dezembro de 2026, quando passei a usar o GitHub Actions em todos os projetos.</p>
{self.cartoes(["publicacoes", "minutos_ate_publicar", "mudancas_com_falha", "minutos_ate_consertar"], "../", inicio=inicio, fim=fim, comparar=comparar)}
<section><h2>Publicações por dia</h2>{linha("Publicações por dia", self.m.por_dia("publicacoes", desde, fim), self.f("publicacoes"))}</section>
<section><h2>Onde as mudanças mais quebram</h2><p>Porcentagem das mudanças que fizeram algum teste, publicação ou conferência falhar. Só entram projetos com cinco mudanças ou mais.</p>{barras(piores, f, {piores[0][0]} if piores else set())}</section>
<section><h2>Projeto por projeto</h2>{tabela(["Projeto", "Mudanças", "Com falha", "Foram ao ar", "Até o ar"], [[f'<a href="https://github.com/anac-borba/{p["nome"]}">{p["nome"]}</a>', numero(p["mudancas"]), f(p["falhas"]), numero(p["publicadas"]), self.f("minutos_ate_publicar")(p["minutos"]) if p["publicadas"] else "não tem site"] for p in projetos], True)}</section>
<section><h2>Para onde vai o tempo de máquina</h2><p>Horas de computador do GitHub, separando o que passou do que falhou.</p>{tabela(["Tipo", "Rodadas", "Falharam", "Horas que passaram", "Horas que falharam"], [[x["tipo"].capitalize(), numero(x["n"]), numero(x["falhas"]), numero(x["passou"], 1), numero(x["falhou"], 1)] for x in fluxos], True)}</section>
<section><h2>O que ficou mais tempo quebrado</h2><p>Da primeira falha até a mesma coisa voltar a passar.</p>{tabela(["Projeto", "O que falhou", "Dia", "Voltou a passar em"], [[q["nome"], escape(q["fluxo"]), dia(q["data_id"]), tempo(q["minutos"])] for q in quebras], True)}</section>
{self.erros_no_ar(inicio, fim)}<section><h2>Como ler</h2><p>As quatro primeiras medidas seguem a ideia das métricas DORA, usadas para avaliar equipes de software. Aqui a equipe é uma pessoa só e os projetos são pequenos, então elas servem para comparar um projeto com o outro, e não com uma empresa.</p></section>"""
        self.pagina("entregas", "Entregas", corpo, "Dados reais do GitHub: tempo até publicar, mudanças com falha e tempo até consertar.")

    def erros_no_ar(self, inicio: date, fim: date) -> str:
        v = self.linhas("SELECT count(DISTINCT site) AS sites, min(data_id) AS desde, max(data_id) AS ate FROM ouro.fato_vigia")[0]
        if not v["sites"]:
            return ""
        fim = max(fim, v["ate"])
        erros = self.linhas("""SELECT e.site, e.tipo, e.data_id, e.vezes, e.situacao, e.voltou, e.minutos_depois, e.repositorio_id, p.mudanca
            FROM ouro.fato_erro_no_ar e LEFT JOIN ouro.fato_entrega p USING (entrega_id) WHERE e.situacao <> 'ignorado' ORDER BY e.primeira_vez_em DESC LIMIT 10""")
        depois = lambda e: "não" if not e["mudanca"] else f'<a href="https://github.com/anac-borba/{e["repositorio_id"]}/commit/{e["mudanca"]}">{e["mudanca"]}</a>, {numero(e["minutos_depois"]) + " min" if e["minutos_depois"] < 90 else numero(e["minutos_depois"] / 60, 1) + " horas"} depois'
        olhados = f'O <a href="https://github.com/anac-borba/monitor-de-erros">Monitor de Erros</a> vigia {numero(v["sites"])} sites meus, e o armazém lê a contagem dele desde {dia(v["desde"])}.'
        corpo = (self.cartoes(["erros_no_ar", "erros_depois_de_publicar"], "../", inicio=inicio, fim=fim, comparar=False)
            + tabela(["Site", "Erro", "Primeira vez", "Vezes", "Veio logo depois de publicar?", "Situação"], [[escape(e["site"]), escape(e["tipo"]), dia(e["data_id"]), numero(e["vezes"]), depois(e), "voltou" if e["voltou"] and e["situacao"] == "aberto" else e["situacao"]] for e in erros], True)
            ) if erros else "<p>Nenhum erro apareceu até a última leitura.</p>"
        return f"""<section><h2>Erros depois de publicar</h2><p>{olhados} Cada erro novo é comparado com a última publicação do mesmo site: se veio nas 24 horas seguintes, ela é a primeira suspeita. O texto do erro fica no Monitor.</p>{corpo}</section>
"""

    def chamada_real(self) -> str:
        inicio, fim, _ = self.periodo_real()
        v = lambda n: self.f(n)(self.m.valor(n, inicio, fim))
        return f"""<section class=chamada><h2>Com dados reais</h2><p>De {dia(inicio)} a {dia(fim)}, publiquei meus sites {v("publicacoes")} vezes. Metade das mudanças foi ao ar em até {v("minutos_ate_publicar").replace(" min", " minuto(s)")}, e {v("mudancas_com_falha")} delas quebraram algo no caminho. Esses números vêm do histórico do GitHub e se atualizam todo dia.</p><p><a href="entregas/">Ver as entregas</a></p></section>"""

    def conclusoes(self) -> None:
        por = self.m.por("erros", "projeto", self.inicio, self.fim)
        total = sum(v for _, v in por)
        crises = self.linhas("SELECT * FROM painel.pnl_efeito_versao WHERE dias > 1")
        guias, (_, atual, erro) = self.guias(), self.previsao()
        perde = self.m.por("tempo_perdido", "maquina", self.comeco, self.fim)
        rende = self.m.por("quadros_por_hora", "maquina", self.inicio, self.fim)
        a_mais, dias = sum(c["perguntas_a_mais"] for c in crises), sum(c["dias"] for c in crises)
        espalhada = next(a for a in self.alertas() if a["regra_id"] == "senha_espalhada" and a["vezes"] >= 100)
        itens = [
            self.anatel.conclusao(),
            ("Versão com defeito grave enche o suporte", f"Foram {len(crises)} versões assim no semestre. Nos {dias} dias em que ficaram no ar, chegaram {numero(a_mais)} perguntas a mais do que o normal. O Monitor avisa na primeira ocorrência, então o suporte pode saber da falha no mesmo dia.", "atendimento/", "Ver o atendimento"),
            (f"{por[0][0]} é o site que mais quebra", f"Dos {numero(total)} erros dos últimos 30 dias, {numero(100 * por[0][1] / total)}% foram nele. É por onde eu começaria.", "saude/", "Ver a saúde dos sites"),
            ("Alguns guias precisam ser reescritos", f"“{escape(guias[0]['titulo'])}” e “{escape(guias[1]['titulo'])}” recebem muita pergunta e quase não ajudam: {numero(guias[0]['ajudou'])}% e {numero(guias[1]['ajudou'])}% de avaliações boas.", "atendimento/", "Ver os guias"),
            (f"A {perde[0][0]} é a máquina para olhar", f"Ela perdeu {numero(perde[0][1], 1, '%')} do tempo com falhas, contra {numero(perde[-1][1], 1, '%')} da {perde[-1][0]}. A que mais rende é a {rende[0][0]}, com {numero(rende[0][1])} quadros por hora.", "operacao/", "Ver a operação"),
            ("Um ataque passou pelo bloqueio, mas não pelo armazém", f"Em {dia(espalhada['data_id'])}, sessenta endereços da mesma rede erraram a senha {numero(espalhada['vezes'])} vezes. Nenhum errou o bastante para ser bloqueado, e só a soma da rede mostrou o ataque.", "seguranca/", "Ver a segurança"),
            (f"O mês deve fechar perto de {numero(atual['previsto'], 0, 'R$')}", f"A mesma conta, refeita nos meses que já fecharam, errou {numero(erro, 1, '%')} em média.", "financas/", "Ver as finanças"),
        ]
        corpo = f"""<h1>Quatro sistemas, um armazém</h1><p class=abre>Juntei os dados do Monitor de Erros, do Corpora, do Cora e do Render Farm num só lugar, para responder perguntas que nenhum deles responde sozinho, e acrescentei uma base pública com {numero(self.anatel.db.execute("SELECT count(*) FROM bronze.anatel_reclamacoes").fetchone()[0] / 1e6)} milhões de linhas. Estas são as conclusões até {dia(self.fim)}.</p>
<p class=aviso>A primeira conclusão usa dados reais da Anatel. As outras são simuladas: saem do código de verdade dos meus projetos, rodando um cenário inventado de julho a dezembro de 2026.</p>
<ol class=conclusoes>{"".join(f'<li><h2>{t}</h2><div><p>{x}</p><p><a href="{c}">{r}</a></p></div></li>' for t, x, c, r in itens)}</ol>{self.chamada_real()}"""
        self.pagina("", "Conclusões", corpo, "Data warehouse e BI dos projetos de Ana Clara Alcântara: três camadas, modelo estrela, contratos de dados e painéis.")

    @staticmethod
    def origens(origem: Linhagem, tabela: str) -> str:
        meio, comeco = origem.caminho(tabela)
        por = Counter(origem.sistemas[c] for c in comeco if c in origem.sistemas)
        passos = [f"<code>{x}</code>" for x in [*comeco, *reversed(meio)]]
        return f"{', '.join(por)}, por este caminho: {' → '.join([', '.join(passos[: len(comeco)]), *passos[len(comeco):]])}."

    def qualidade(self) -> None:
        ler_json = lambda n: json.loads((RAIZ / f"docs/{n}.json").read_text())
        mutacoes, nomes, plantados = ler_json("mutacoes"), ler_json("duplicados"), ler_json("plantados")
        contam = [e for e in mutacoes["estragos"] if e["resultado"] != "sem efeito"]
        por_tipo = Counter(e["tipo"] for e in contam)
        pegos = Counter(e["tipo"] for e in contam if e["resultado"] == "percebido")
        melhor = max(nomes, key=lambda n: n["f1"])
        letra = next(n for n in nomes if "Jaro" in n["jeito"])
        vistos = suspeitos([x for (x,) in self.db.execute("SELECT DISTINCT nome FROM ouro.dim_estabelecimento").fetchall()], melhor["corte"])
        estranhos = self.linhas("SELECT * FROM ouro.fato_anomalia ORDER BY data_id DESC LIMIT 12")
        crises = self.linhas("SELECT modulo, de, ate FROM painel.pnl_efeito_versao")
        motivo = lambda a: next((f"Versão com defeito em {c['modulo']}" for c in crises if c["de"] <= a["data_id"] <= c["ate"]), "Sem explicação ainda")
        um = lambda v: numero(v, 1, "%")
        corpo = f"""<h1>Qualidade</h1><p class=abre>Como sei que os números deste site estão certos, e o que ainda pode passar.</p>
<section><h2>Os testes pegam erro de verdade?</h2><p>Teste que passa não prova nada sozinho. Por isso, uma ferramenta estraga as contas de propósito, uma por vez, e vê se algum teste percebe. Na primeira vez, eles perceberam só {um(mutacoes["antes"])}. Escrevi provas com a resposta já conhecida para o que escapou, e agora percebem {um(mutacoes["nota"])} dos {len(contam)} estragos que mudam algum número.</p>
{tabela(["Estrago", "Quantos", "Percebidos"], [[t.capitalize(), numero(n), numero(pegos[t])] for t, n in por_tipo.most_common()], True)}
<p style=margin-top:18px>A ideia se chama teste de mutação. A lista completa está em <a href="{REPO}/blob/main/docs/mutacoes.json">mutacoes.json</a>.</p></section>
<section><h2>Erros plantados na base da Anatel</h2><p>Peguei {numero(plantados["linhas"])} linhas reais de {plantados["mediu"]}, plantei erros conhecidos e vi quantos cada conferência acha. O básico confere campo vazio, tipo, data possível e lista de valores aceitos. A outra também aprende com os anos anteriores o que costuma andar junto, como o código e o nome do município.</p>
{tabela(["Erro plantado", "O básico acha", "Com o histórico"], [[t["erro"], um(t["basico"]), um(t["historico"])] for t in plantados["tipos"]], True)}
<p style=margin-top:18px>Somando os erros de linha, o básico acha {um(plantados["total"]["basico"])} e o histórico leva a {um(plantados["total"]["historico"])}. O custo são {numero(plantados["falsos"]["historico"])} alarmes em linhas que não mexi, um a cada {numero(plantados["linhas"] / plantados["falsos"]["historico"])}. Muitos mostram mudanças de verdade: município que trocou de nome, município novo e empresa que cresceu rápido.</p>
<p>A linha copiada quase nunca é achada, porque a própria Anatel publica linhas iguais que podem ser pedidos diferentes. E a conferência de volume, que acha estado ou empresa com o total errado, também avisou em {plantados["volume"]["falsos"]} de {numero(plantados["volume"]["casos"])} meses normais.</p>
<p class=aviso>Eu escolhi os erros e escrevi as conferências, então a nota vale para estes erros. Os cortes foram escolhidos em 2025, e a medida é a média de {plantados["rodadas"]} sorteios em {plantados["mediu"]}. O passo a passo está na <a href="{REPO}/blob/main/docs/decisoes/0018-plantar-erros-em-dado-real.md">decisão 18</a>.</p></section>
<section><h2>Dias fora do normal</h2><p>Para cada tabela que recebe dado todo dia, comparo o número de linhas com os mesmos tipos de dia das oito semanas anteriores. O que foge muito aparece aqui, inclusive um dia em que não chega nada.</p>
{tabela(["Dia", "Tabela", "O que houve", "Linhas", "Normal", "Motivo"], [[dia(a["data_id"]), f"<code>{a['tabela']}</code>", a["tipo"], numero(a["linhas"]), numero(a["esperado"]), motivo(a)] for a in estranhos], True)}</section>
<section><h2>O mesmo nome escrito de outro jeito</h2><p>“Farmácia Bela Vista” e “PIX ENVIADO FARM BELA VISTA LTDA” são o mesmo lugar. Comparei quatro jeitos de descobrir isso, em {numero(melhor["nomes"])} nomes inventados em que eu sei a resposta. O corte de cada um foi escolhido em outro conjunto.</p>
{tabela(["Jeito", "Achados que estavam certos", "Pares encontrados", "Comparações"], [[escape(n["jeito"]), um(n["precisao"]), um(n["cobertura"]), numero(n["contas"])] for n in nomes], True)}
<p style=margin-top:18px>O melhor foi {escape(melhor["jeito"][0].lower() + melhor["jeito"][1:])}. Ele só compara nomes que dividem um pedaço raro, e por isso fez {numero(letra["contas"] / melhor["contas"])} vezes menos comparações do que olhar todos os pares. Ainda erra: um em cada {numero(100 / (100 - melhor["precisao"]))} achados não é o mesmo lugar, então ele só sugere, e uma pessoa confirma.</p>
<p>Neste armazém, ele achou: {"; ".join(f"“{escape(a)}” e “{escape(b)}”" for a, b, _ in vistos) or "nenhum par"}.</p></section>"""
        self.pagina("qualidade", "Qualidade", corpo, "Testes de mutação, dias fora do normal e nomes duplicados no armazém de dados.")

    def metricas(self) -> None:
        nomes, origem, da_anatel = dict(MENU), Linhagem(), Linhagem(ALVO / "manifest.json", DICIONARIO)
        corpo = "<h1>Dicionário de métricas</h1><p class=abre>Cada número tem uma definição só. Os painéis e as medidas do Power BI saem deste dicionário, então o mesmo nome nunca mostra dois valores.</p>"
        for chave, m in [*self.m.metricas.items(), *self.anatel.m.metricas.items()]:
            mapa = origem if chave in origem.metricas else da_anatel
            corpo += f"""<section class=metrica id={chave} style=margin:0><h2>{m["nome"]}</h2><p>{m["definicao"]}</p><p class=mudou>Usada em <a href="../{m["painel"]}/">{nomes[m["painel"]]}</a>. {dict(mais="Quanto maior, melhor.", menos="Quanto menor, melhor.", nenhum="Subir ou cair não é bom nem ruim por si só.")[m["bom"]]}</p>
<details><summary>Ver a conta e a origem</summary><p>Vem de {self.origens(mapa, m["tabela"])}</p><pre><code>{escape(f"SELECT {m['sql']}{chr(10)}FROM ouro.{m['tabela']}" + (chr(10) + "WHERE " + (m.get("onde") or m.get("retrato")) if m.get("onde") or m.get("retrato") else ""))}</code></pre>{f"<pre><code>{escape(m['dax'])}</code></pre>" if "dax" in m else ""}</details></section>"""
        self.pagina("metricas", "Métricas", corpo, "Definição única de cada número usado nos painéis.")

    def catalogo(self) -> None:
        contratos, _ = ler()
        corpo = "<h1>Catálogo de dados</h1><p class=abre>O que é cada campo, de onde vem, quem pode ver e por quanto tempo fica guardado.</p>"
        corpo += """<section><h2>Dados pessoais</h2><p>O que identifica alguém não sai do sistema de origem. O texto das perguntas do Corpora, a chave de acesso do Monitor e a pilha de cada erro ficam lá. Aqui entram só marcas no lugar do nome, para contar pessoas, e elas também têm prazo.</p>"""
        sens = [[f"{c['sistema']}", f"<code>{n}.{campo}</code>", d["sensibilidade"], escape(d["descricao"])] for c in contratos for n, t in c["tabelas"].items() for campo, d in t["campos"].items() if d.get("sensibilidade")]
        corpo += tabela(["Sistema", "Campo", "Cuidado", "O que é"], sens, True) + f'<p>As regras completas estão em <a href="{REPO}/blob/main/docs/governanca.md">governança e LGPD</a>.</p></section>'
        corpo += "<section><h2>Origem</h2><p>Cada tabela tem um contrato. Se a origem mudar o formato sem avisar, a carga para. Se uma linha vier errada, ela vai para a quarentena e o resto segue.</p>"
        escrever_odcs(SAIDA / "catalogo/contratos")
        corpo = corpo.removesuffix("</p>") + ' Eles também saem no formato aberto <a href="https://bitol-io.github.io/open-data-contract-standard/">ODCS</a>, que outras ferramentas leem.</p>'
        for c in contratos:
            corpo += f"<h3 style=margin-top:28px>{c['sistema']}</h3><p>Atualiza {c['atualizacao']}. <a href=\"contratos/{c['fonte']}.odcs.yaml\">Contrato em ODCS</a></p>"
            for n, t in c["tabelas"].items():
                corpo += f"<details><summary><code>{n}</code> {escape(t['descricao'])}</summary><p style=margin-top:10px>Uma linha é {t['grao']}. Fica guardada por {t['guarda']}.</p>".replace("guardada por enquanto", "guardada enquanto").replace("guardada por permanente", "guardada para sempre")
                corpo += tabela(["Campo", "Tipo", "Obrigatório", "O que é"], [[f"<code>{campo}</code>", d["tipo"].lower(), "sim" if d.get("obrigatorio") else "não", escape(d["descricao"])] for campo, d in t["campos"].items()], True) + "</details>"
        corpo += "</section><section><h2>Tabelas prontas</h2><p>As que os painéis e o Power BI usam.</p>"
        for t in yaml.safe_load((RAIZ / "transformacao/models/ouro/ouro.yml").read_text())["models"]:
            n = self.db.execute(f"SELECT count(*) FROM ouro.{t['name']}").fetchone()[0]
            corpo += f"<details><summary><code>{t['name']}</code> {escape(t['description'])}</summary><p style=margin-top:10px>{numero(n)} linhas.</p>" + tabela(["Campo", "Tipo", "O que é"], [[f"<code>{c['name']}</code>", c["data_type"].lower(), escape(c["description"])] for c in t["columns"]], True) + "</details>"
        self.pagina("catalogo", "Catálogo", corpo + "</section>", "Catálogo de dados: significado, origem, sensibilidade e prazo de cada campo.")

    def consultar(self) -> None:
        pasta, motor = SAIDA / "consultar", RAIZ / "node_modules/@duckdb/duckdb-wasm/dist"
        (pasta / "dados").mkdir(parents=True)
        shutil.copy(motor / "duckdb-eh.wasm", pasta / "motor.wasm")
        (pasta / "motor.js").write_text(re.sub(r"\n//# sourceMappingURL=.*", "", (motor / "duckdb-browser-eh.worker.js").read_text()))
        subprocess.run([RAIZ / "node_modules/.bin/esbuild", AQUI / "consultar.ts", "--bundle", "--minify", "--format=iife", "--platform=browser", "--log-level=error", f"--outfile={pasta / 'consultar.js'}"], check=True)
        tabelas = []
        for t in yaml.safe_load((RAIZ / "transformacao/models/ouro/ouro.yml").read_text())["models"]:
            colunas = [{"nome": c["name"], "tipo": c["data_type"].replace(" WITH TIME ZONE", ""), "descricao": c["description"]} for c in t["columns"]]
            campos = ", ".join(f"{c['name']} AT TIME ZONE 'UTC' AS {c['name']}" if c["data_type"].endswith("TIME ZONE") else c["name"] for c in t["columns"])
            self.db.execute(f"COPY (SELECT {campos} FROM ouro.{t['name']}) TO '{pasta / 'dados' / t['name']}.csv' (HEADER, DELIMITER ',')")
            tabelas.append({"nome": t["name"], "descricao": t["description"], "linhas": self.db.execute(f"SELECT count(*) FROM ouro.{t['name']}").fetchone()[0],
                            "colunas": colunas})
        (pasta / "tabelas.json").write_text(json.dumps(tabelas, ensure_ascii=False, separators=(",", ":")))
        exemplos = yaml.safe_load((AQUI / "exemplos.yml").read_text())
        for e in exemplos:
            self.db.execute("SET search_path = 'ouro,main'")
            assert self.db.execute(e["sql"]).fetchall(), e["pergunta"]
        self.db.execute("RESET search_path")
        corpo = f"""<h1>Pergunte ao armazém</h1><p class=abre>Um banco DuckDB com o modelo estrela inteiro, rodando no seu navegador. Escreva em SQL ou comece por um exemplo.</p>{AVISO}
<section class=consulta><div class=exemplos>{"".join(f'<button type=button data-sql="{escape(e["sql"])}">{escape(e["pergunta"])}</button>' for e in exemplos)}</div>
<label for=sql>Consulta</label><textarea id=sql spellcheck=false autocapitalize=off autocomplete=off rows=8>{escape(exemplos[0]["sql"])}</textarea>
<div class=acao><button id=rodar type=button>Consultar</button><span id=aviso role=status></span></div>
<div id=saida class=rola tabindex=0 role=region aria-label=Resultado></div></section>
<section><h2>O que tem dentro</h2><p>Toque numa tabela para ver as colunas.</p>{"".join(f"<details><summary><code>{t['nome']}</code> {escape(t['descricao'])}, {numero(t['linhas'])} linhas</summary>" + tabela(["Coluna", "Tipo", "O que é"], [[f"<code>{c['nome']}</code>", c["tipo"].lower(), escape(c["descricao"])] for c in t["colunas"]], True) + "</details>" for t in tabelas)}</section>"""
        csp = CSP.replace("script-src 'self'", "script-src 'self' 'wasm-unsafe-eval'").replace("connect-src ", "worker-src 'self';connect-src 'self' ")
        self.pagina("consultar", "Consultar", corpo, "Consulte o modelo estrela em SQL, com um banco que roda no navegador.", csp=csp, cabeca="<script defer src=consultar.js></script>")

    def arquitetura(self) -> None:
        origem = Linhagem()
        q = self.linhas("SELECT l.fonte, l.tabela, sum(l.linhas) AS linhas, sum(l.recusadas) AS recusadas, count(*) AS lotes FROM bronze._lotes l GROUP BY 1, 2 ORDER BY 1, 3 DESC")
        motivos = self.linhas("SELECT motivo, count(*) AS n FROM bronze.quarentena GROUP BY 1 ORDER BY 2 DESC")
        testes = json.loads((RAIZ / "transformacao/target/run_results.json").read_text())["results"]
        passou = sum(r["status"] == "pass" for r in testes)
        assert passou, "rode dbt build antes de montar o site"
        corpo = f"""<h1>Arquitetura</h1><p class=abre>O dado chega bruto, é limpo e depois vira tabela pronta para pergunta. Cada camada só lê a anterior.</p>
<section><h2>Caminho do dado</h2><div class=largo tabindex=0 role=group aria-label=Desenho>{CAMINHO}</div></section>
<section><h2>Se uma origem parar, o que para junto</h2><p>O caminho de cada número sai do mapa que o dbt escreve ao montar o modelo, então nunca fica desatualizado. Em <a href="../metricas/">Métricas</a>, cada uma mostra o próprio caminho.</p>{tabela(["Origem", "Tabela", "Métricas que dependem dela"], [[origem.sistemas.get(o, ""), f"<code>{o}</code>", ", ".join(f'<a href="../metricas/#{m}">{origem.metricas[m]["nome"]}</a>' for m in ms)] for o, ms in sorted(origem.por_origem.items(), key=lambda x: (origem.sistemas.get(x[0], ""), x[0]))], True)}</section>
<section><h2>Modelo estrela</h2><p>Os fatos guardam o que aconteceu e as dimensões guardam com quem, onde e quando. Data e módulo são compartilhadas, e é isso que deixa comparar os sistemas.</p><div class=largo tabindex=0 role=group aria-label=Desenho>{ESTRELA}</div><p style=margin-top:18px>As reclamações da Anatel têm uma estrela só delas, num banco separado: <code>fato_reclamacao</code>, ligado a <code>dim_mes</code>, <code>dim_municipio</code>, <code>dim_empresa</code>, <code>dim_problema</code> e <code>dim_contato</code>.</p></section>
<section><h2>Qualidade</h2><p>Na última montagem, os {passou} testes do modelo passaram. Entre outras coisas, eles conferem se nenhum erro contado pelo Monitor se perdeu no caminho e se o total de cada painel bate com o fato.</p>
{tabela(["Origem", "Linhas recebidas", "Em quarentena", "Lotes"], [[f"<code>{x['fonte']}.{x['tabela']}</code>", numero(x["linhas"]), numero(x["recusadas"]), numero(x["lotes"])] for x in q], True)}
<p style=margin-top:18px>Motivos da quarentena: {", ".join(f"{x['motivo']} ({x['n']})" for x in motivos)}. O cenário simulado põe essas linhas ruins de propósito, para provar que o contrato pega.</p></section>
<section><h2>No Power BI</h2><p>O mesmo modelo sai como projeto do Power BI, com tabelas, ligações, medidas e uma página por painel. <a href="../power-bi.zip">Baixar o pacote</a> ou <a href="{REPO}/blob/main/powerbi/README.md">ver como abrir</a>. Ele também sobe para o <a href="{REPO}/tree/main/nuvem">BigQuery</a>, com as mesmas métricas.</p></section>
<section><h2>Por que assim</h2><p>Cada escolha tem um registro com as opções que descartei e o motivo: <a href="{REPO}/tree/main/docs/decisoes">decisões de arquitetura</a>.</p></section>"""
        self.pagina("arquitetura", "Arquitetura", corpo, "Camadas, modelo estrela e qualidade do armazém de dados.")


def caixa(x: int, y: int, larg: int, titulo: str, sub: str = "", forte: bool = False, alto: int = 54) -> str:
    return f'<g{" class=f" if forte else ""}><rect x={x} y={y} width={larg} height={alto} rx=10 /><text class=t x={x + 14} y={y + (23 if sub else 32)}>{titulo}</text><text class=s x={x + 14} y={y + 41}>{sub}</text></g>'


CAMINHO = (
    '<svg class=desenho viewBox="0 0 960 482" role=img aria-label="Sete origens entram pela camada bronze, passam por prata e ouro e chegam aos painéis e ao Power BI"><path d="M170 37H200V147H226M170 105H200M170 173H200V147M170 241H200V147M170 309H200V147M170 377H200V147M170 445H200V147M380 147H410M564 147H594M748 147H770V71H792M770 147H792M770 147V223H792M303 174V226" />'
    + "".join(caixa(0, 10 + i * 68, 170, n, s) for i, (n, s) in enumerate([("Monitor de Erros", "de hora em hora"), ("Corpora", "todo dia"), ("Cora (demonstração)", "toda semana"), ("Render Farm", "mudanças do dia"), ("GitHub, dado real", "todo dia"), ("Sites no ar, real", "todo dia"), ("Anatel, dado real", "todo mês")]))
    + caixa(226, 120, 154, "Bronze", "contrato conferido") + caixa(226, 226, 154, "Quarentena", "linha e motivo") + caixa(410, 120, 154, "Prata", "limpo e sem repetir") + caixa(594, 120, 154, "Ouro", "modelo estrela", True)
    + caixa(792, 44, 168, "Painéis", "este site") + caixa(792, 120, 168, "Power BI", "arquivos e medidas") + caixa(792, 196, 168, "Catálogo", "campos e prazos") + "</svg>"
)
FATOS = [("fato_ocorrencia", ["dim_projeto", "dim_versao", "dim_erro", "dim_navegador"]), ("fato_ciclo_erro", ["dim_erro", "dim_projeto"]), ("fato_uso_guia", ["dim_guia"]), ("fato_transacao", ["dim_estabelecimento"]), ("fato_tentativa", ["dim_maquina", "dim_trabalho"]), ("fato_acesso", []), ("fato_consulta", []), ("fato_alerta", ["dim_regra"]), ("fato_execucao", ["dim_repositorio"]), ("fato_entrega", ["dim_repositorio"]), ("fato_quebra", ["dim_repositorio"]), ("fato_vigia", ["dim_repositorio"]), ("fato_erro_no_ar", ["dim_repositorio", "fato_entrega"]), ("fato_anomalia", [])]
ESTRELA = '<svg class=desenho viewBox="0 0 960 1102" role=img aria-label="Catorze fatos ligados à dimensão de data; três deles ligados também à dimensão de módulo">' + "".join(
    f'<path d="M470 {37 + i * 78}H500" />{"" if i > 2 else f"<path d=\"M150,115H190V{37 + i * 78}H270\" />"}<path d="M150,271H210V{43 + i * 78}H270" />'
    + caixa(270, 10 + i * 78, 200, f, {"fato_ocorrencia": "uma ocorrência", "fato_ciclo_erro": "de aberto a resolvido", "fato_uso_guia": "uma pergunta ou nota", "fato_transacao": "uma transação", "fato_tentativa": "uma tentativa", "fato_acesso": "uma entrada ou recusa", "fato_consulta": "uma consulta", "fato_alerta": "um alerta", "fato_execucao": "um teste ou publicação", "fato_entrega": "uma mudança enviada", "fato_quebra": "de falhar a passar", "fato_vigia": "um site num dia", "fato_erro_no_ar": "um erro diferente", "fato_anomalia": "um dia fora do normal"}[f], True)
    + f'<text x=512 y={42 + i * 78}>{", ".join(ds)}</text>'
    for i, (f, ds) in enumerate(FATOS)
) + caixa(0, 88, 150, "dim_modulo", "compartilhada") + caixa(0, 244, 150, "dim_data", "compartilhada") + "</svg>"


def construir() -> int:
    shutil.rmtree(SAIDA, ignore_errors=True)
    SAIDA.mkdir()
    shutil.copytree(AQUI / "fontes", SAIDA / "fontes")
    for a in ("estilo.css", "dicas.js", "monitor.js"):
        shutil.copy(AQUI / a, SAIDA / a)
    with duckdb.connect(str(RAIZ / "dados/armazem.duckdb"), read_only=True) as db, duckdb.connect(str(BANCO_ANATEL), read_only=True) as anatel:
        s = Site(db, anatel)
        for p in (s.conclusoes, s.reclamacoes, s.saude, s.atendimento, s.financas, s.operacao, s.seguranca, s.entregas, s.qualidade, s.metricas, s.consultar, s.catalogo, s.arquitetura):
            p()
    pacote = RAIZ / "dados/powerbi"
    if pacote.exists():
        shutil.make_archive(str(SAIDA / "power-bi"), "zip", pacote)
    return len(list(SAIDA.rglob("index.html")))


if __name__ == "__main__":
    print(f"{construir()} páginas em _site")
