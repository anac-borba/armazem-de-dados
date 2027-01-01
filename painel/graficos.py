from __future__ import annotations

from datetime import date
from html import escape
from math import ceil, floor, log10

L, MESES = 720, ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]


def numero(v: float | None, casas: int = 0, unidade: str = "") -> str:
    if v is None:
        return "sem dado"
    t = f"{v:,.{casas}f}".translate(str.maketrans(",.", ".,"))
    return f"R$ {t}" if unidade == "R$" else f"{t}{unidade}"


def dia(d: date) -> str:
    return f"{d.day} {MESES[d.month - 1]}"


def mes(ano_mes: str) -> str:
    return f"{MESES[int(ano_mes[5:]) - 1]} {ano_mes[2:4]}"


def escala(maximo: float) -> list[float]:
    if maximo <= 0:
        return [0, 1]
    base = 10 ** floor(log10(maximo / 3))
    passo = next(k * base for k in (1, 2, 2.5, 5, 10) if maximo / (k * base) <= 4)
    return [passo * i for i in range(ceil(maximo / passo) + 1)]


def tabela(cabecas: list[str], linhas: list[list[str]], aberta: bool = False) -> str:
    t = "<div class=rola tabindex=0 role=group aria-label=Tabela><table><thead><tr>" + "".join(f"<th scope=col>{escape(c)}</th>" for c in cabecas) + "</tr></thead><tbody>"
    t += "".join("<tr>" + "".join(f"<td>{c}</td>" for c in linha) + "</tr>" for linha in linhas) + "</tbody></table></div>"
    return t if aberta else f"<details><summary>Ver em tabela</summary>{t}</details>"


def barras(itens: list[tuple[str, float]], formato, destaque: set[str] = frozenset(), links: dict[str, str] | None = None, cheio: float | None = None) -> str:
    maior = cheio or max((v for _, v in itens), default=1) or 1
    r = "<ul class=barras>"
    for nome, v in itens:
        rotulo = f'<a href="{links[nome]}">{escape(nome)}</a>' if links and nome in links else escape(nome)
        r += f'<li{" class=forte" if nome in destaque else ""}><span class=nome>{rotulo}</span><span class=trilho><i style="width:{max(v / maior * 100, 0.6):.1f}%"></i></span><b>{formato(v)}</b></li>'
    return r + "</ul>"


def _moldura(titulo: str, alto: int, corpo: str, topo: float, formato, y) -> str:
    grade = "".join(f'<line class=grade x1=44 x2={L} y1={y(v):.1f} y2={y(v):.1f} /><text class=eixo x=36 y={y(v) + 4:.1f} text-anchor=end>{formato(v)}</text>' for v in escala(topo))
    return f'<svg viewBox="0 0 {L} {alto}" role="{"group" if "tabindex" in corpo or "href" in corpo else "img"}" aria-label="{escape(titulo)}">{grade}{corpo}</svg>'


def linha(titulo: str, serie: list[tuple[date, float]], formato, marcas: list[tuple[date, str]] = (), cor: str = "a", alto: int = 220, mensal: bool = False) -> str:
    quando = (lambda d: mes(f"{d:%Y-%m}")) if mensal else dia
    topo = max((v for _, v in serie), default=1)
    maximo, base, n = escala(topo)[-1], alto - 26, max(len(serie) - 1, 1)
    x = lambda i: 50 + i * (L - 62) / n
    y = lambda v: base - v / maximo * (base - 30)
    pos = {d: i for i, (d, _) in enumerate(serie)}
    pontos = " ".join(f"{x(i):.1f},{y(v):.1f}" for i, (_, v) in enumerate(serie))
    corpo, ultimo = "", -99.0
    for d, texto in marcas:
        if d in pos:
            px = x(pos[d])
            corpo += f'<line class=marca x1={px:.1f} x2={px:.1f} y1=18 y2={base} />'
            if px - ultimo > 58:
                corpo += f'<text class=eixo x={min(px, L - 20):.1f} y=12 text-anchor=middle>{escape(texto)}</text>'
                ultimo = px
    corpo += f'<path class="area {cor}" d="M{x(0):.1f},{base} L{pontos.replace(" ", " L")} L{x(len(serie) - 1):.1f},{base} Z" /><polyline class="traco {cor}" points="{pontos}" />'
    for i, (d, _) in enumerate(serie):
        if mensal:
            if d.month == 1 and x(i) < L - 24:
                corpo += f'<text class=eixo x={x(i):.1f} y={alto - 6} text-anchor=middle>{d.year}</text>'
        elif d.day == 1 and x(i) < L - 24 or (len(serie) <= 35 and i % 7 == 0 and d.day != 1 and x(i) < L - 24):
            corpo += f'<text class=eixo x={x(i):.1f} y={alto - 6} text-anchor=middle>{dia(d) if len(serie) <= 35 else MESES[d.month - 1]}</text>'
    dados = "|".join(f"{x(i):.1f};{y(v):.1f};{quando(d)};{formato(v)}" for i, (d, v) in enumerate(serie))
    return f'<div class=interativo data-pontos="{escape(dados)}">{_moldura(titulo, alto, corpo, topo, formato, y)}</div>'


def colunas(titulo: str, itens: list[tuple[str, float, str]], formato, destaque: set[str] = frozenset(), referencia: dict[str, float] | None = None, nome_referencia: str = "", alto: int = 230, links: dict[str, str] | None = None) -> str:
    referencia = referencia or {}
    topo = max([v for _, v, _ in itens] + list(referencia.values()), default=1)
    maximo, base, passo = escala(topo)[-1], alto - 26, (L - 52) / max(len(itens), 1)
    largura, y = min(34, passo - 4), lambda v: base - v / maximo * (base - 14)
    corpo = ""
    for i, (nome, v, dica) in enumerate(itens):
        cx, h = 50 + passo * (i + 0.5), base - y(v)
        r = min(4, h)
        forma = f"M{cx - largura / 2:.1f},{base} v{-(h - r):.1f} q0,{-r:.1f} {r:.1f},{-r:.1f} h{largura - 2 * r:.1f} q{r:.1f},0 {r:.1f},{r:.1f} v{h - r:.1f} Z"
        coluna = f'<rect class=alvo x={cx - passo / 2:.1f} y=0 width={passo:.1f} height={base} /><path class="coluna{" forte" if nome in destaque else ""}" d="{forma}" />'
        if nome in referencia:
            coluna += f'<line class=previsto x1={cx - largura / 2 - 4:.1f} x2={cx + largura / 2 + 4:.1f} y1={y(referencia[nome]):.1f} y2={y(referencia[nome]):.1f} />'
        grupo = f'<g data-dica="{escape(dica)}" tabindex=0 role=img aria-label="{escape(dica)}">{coluna}</g>'
        if links and nome in links:
            grupo = f'<a href="{links[nome]}" data-dica="{escape(dica)}" aria-label="{escape(dica)}">{coluna}</a>'
        corpo += grupo
        if len(itens) <= 14 or i % 2 == 0:
            corpo += f'<text class=eixo x={cx:.1f} y={alto - 6} text-anchor=middle>{escape(nome)}</text>'
    legenda = f'<p class=legenda><span class=l-coluna></span>{escape(titulo)}<span class=l-previsto></span>{escape(nome_referencia)}</p>' if referencia else ""
    return f'{legenda}<div class=interativo>{_moldura(titulo, alto, corpo, topo, formato, y)}</div>'
