"""Inventa estabelecimentos e os jeitos como o mesmo nome aparece em extratos, para medir a busca de duplicados."""

from __future__ import annotations

import random

TIPOS = ["Padaria", "Farmácia", "Mercado", "Restaurante", "Papelaria", "Clínica", "Oficina", "Livraria", "Ótica", "Pet Shop", "Academia", "Lanchonete", "Floricultura", "Sorveteria", "Auto Posto", "Loja de Calçados"]
NOMES = ["Bela Vista", "São José", "São João", "Santa Clara", "Santa Clarinha", "Estrela do Sul", "Estrela Norte", "Boa Esperança", "Nova Esperança", "Dois Irmãos", "Três Irmãos", "Jardim América", "Jardim das Américas", "Ponto Certo", "Bom Preço", "Bom Gosto", "Flor do Cerrado", "Rei do Cerrado", "Monte Verde", "Vale Verde", "Aurora", "Horizonte", "Central", "Imperial", "Primavera", "Oliveira", "Moreira", "Pereira", "Ipiranga", "Bandeirantes"]
CIDADES = ["GOIANIA", "GOIANIA GO", "SAO PAULO BR", "ANAPOLIS", "BRASILIA DF"]
FORMAS = ["LTDA", "ME", "EIRELI", "S/A", "COMERCIO LTDA"]
MEIOS = ["PIX ENVIADO ", "COMPRA CARTAO ", "PAG*", "MP *", "PIX QRS "]
CURTAS = {"Restaurante": "REST", "Farmácia": "FARM", "Papelaria": "PAPEL", "Mercado": "MERC", "Academia": "ACAD", "Clínica": "CLIN", "Lanchonete": "LANCH", "Loja de Calçados": "CALCADOS", "Auto Posto": "POSTO"}


def errar(nome: str, r: random.Random) -> str:
    i = r.randrange(1, len(nome) - 1)
    return r.choice([nome[:i] + nome[i + 1 :], nome[:i] + nome[i + 1] + nome[i] + nome[i + 2 :], nome[:i] + nome[i] + nome[i:]])


def variar(tipo: str, nome: str, r: random.Random) -> str:
    s = f"{tipo} {nome}"
    if r.random() < 0.25 and tipo in CURTAS:
        s = f"{CURTAS[tipo]} {nome}"
    elif r.random() < 0.12:
        s = f"{nome} {tipo}"
    if r.random() < 0.35:
        s = errar(s, r)
    if r.random() < 0.3:
        s += " " + r.choice(FORMAS)
    if r.random() < 0.3:
        s += " " + r.choice(CIDADES)
    if r.random() < 0.3:
        s = r.choice(MEIOS) + s
    if r.random() < 0.15:
        s += f" {r.randrange(1, 9999):04d}"
    if r.random() < 0.15:
        s = s[:22]
    return s.upper() if r.random() < 0.6 else s


def inventar(quantos: int = 300, semente: int = 7) -> list[tuple[str, int]]:
    """Cada item é um nome e o número do estabelecimento de verdade."""
    r = random.Random(semente)
    todos = [(t, n) for t in TIPOS for n in NOMES]
    r.shuffle(todos)
    return sorted({(variar(t, n, r) if v else f"{t} {n}", i) for i, (t, n) in enumerate(todos[:quantos]) for v in range(r.randint(1, 4))})
