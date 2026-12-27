"""Simula o uso da porta de acesso no semestre. Quem decide se libera é a mesma regra de armazem/acesso.py."""

import hashlib
import json
import random
from datetime import UTC, datetime, timedelta

from armazem.acesso import decidir, perfis
from armazem.contratos import RAIZ

CENARIO = json.loads((RAIZ / "fontes/cenario.json").read_text())
PESSOAS = {"p-01": "atendimento", "p-02": "atendimento", "p-03": "analise", "p-04": "seguranca", "p-05": "engenharia"}
COSTUMA = {
    "atendimento": [["ouro.fato_uso_guia", "ouro.dim_guia"], ["painel.pnl_versao"], ["painel.pnl_efeito_versao"]],
    "analise": [["ouro.fato_ocorrencia", "ouro.dim_projeto"], ["ouro.fato_transacao"], ["ouro.fato_tentativa", "ouro.dim_maquina"], ["painel.pnl_gasto_mes"]],
    "seguranca": [["ouro.fato_alerta", "ouro.dim_regra"], ["ouro.fato_acesso"], ["ouro.fato_consulta"]],
    "engenharia": [["bronze.quarentena"], ["prata.prt_eventos"], ["ouro.fato_ocorrencia"]],
}
PROIBIDO = {"atendimento": ["ouro.fato_transacao"], "analise": ["bronze.monitor_eventos"], "seguranca": ["ouro.fato_transacao"], "engenharia": ["ouro.fato_transacao"]}


def principal() -> None:
    sorte, regras, linhas = random.Random(CENARIO["semente"]), perfis(), []
    inicio, fim = (datetime.fromisoformat(CENARIO[x] + "T03:00:00+00:00") for x in ("inicio", "fim"))

    def consulta(quando: datetime, quem: str, tabelas: list[str], entregues: int) -> None:
        motivo = decidir(regras[PESSOAS[quem]], tabelas)
        linhas.append({"consulta_id": hashlib.sha256(f"{quando.isoformat()}{quem}{len(linhas)}".encode()).hexdigest()[:16], "quando": int(quando.timestamp() * 1000), "quem": quem,
                       "perfil": PESSOAS[quem], "tabelas": ", ".join(tabelas), "resultado": "negada" if motivo else "liberada", "motivo": motivo, "linhas": 0 if motivo else entregues})

    dia = inicio
    while dia < fim:
        if dia.weekday() < 5:
            for quem, perfil in PESSOAS.items():
                for _ in range(sorte.randint(1, 6)):
                    quando = dia + timedelta(hours=8, seconds=sorte.randrange(9 * 3600))
                    engano = sorte.random() < 0.03
                    consulta(quando, quem, PROIBIDO[perfil] if engano else sorte.choice(COSTUMA[perfil]), sorte.randint(5, 400))
        dia += timedelta(days=1)

    insiste, retira = datetime(2026, 10, 21, 17, tzinfo=UTC), datetime(2026, 12, 15, 21, tzinfo=UTC)
    for i in range(9):
        consulta(insiste + timedelta(minutes=3 * i), "p-02", ["ouro.fato_transacao"] if i % 2 else ["ouro.dim_estabelecimento", "ouro.fato_transacao"], 0)
    for i in range(4):
        consulta(retira + timedelta(minutes=6 * i), "p-03", ["ouro.fato_ocorrencia"], 14_000)

    por_lote: dict[datetime, list[dict]] = {}
    for x in sorted(linhas, key=lambda x: x["quando"]):
        por_lote.setdefault(inicio + timedelta(days=(datetime.fromtimestamp(x["quando"] / 1000, UTC) - inicio).days + 1), []).append(x)
    pasta = RAIZ / "dados/chegada/armazem/consultas"
    pasta.mkdir(parents=True, exist_ok=True)
    arquivos: dict[str, list[str]] = {}
    for extraido, grupo in por_lote.items():
        texto = extraido.strftime("%Y-%m-%dT%H:%M:%S.000Z")
        lote = hashlib.sha256(f"armazem.consultas.{texto}".encode()).hexdigest()[:10]
        arquivos.setdefault(texto[:7], []).extend(json.dumps({"_extraido_em": texto, "_lote": lote, **x}, ensure_ascii=False) for x in grupo)
    for mes, conteudo in arquivos.items():
        (pasta / f"{mes}.jsonl").write_text("\n".join(conteudo) + "\n")

    gabarito = RAIZ / "dados/gabarito.json"
    ataques = [x for x in json.loads(gabarito.read_text()) if "." in x["origem"]]
    ataques += [{"dia": "2026-10-21", "regra": "insiste_no_proibido", "origem": "p-02", "o_que": "Alguém do atendimento tenta ver transações nove vezes seguidas"},
                {"dia": "2026-12-15", "regra": "retirada_fora_do_normal", "origem": "p-03", "o_que": "Alguém da análise baixa 56 mil linhas numa noite"}]
    gabarito.write_text(json.dumps(sorted(ataques, key=lambda x: x["dia"]), ensure_ascii=False, indent=1))
    print(f"{len(linhas)} consultas na porta de acesso")


if __name__ == "__main__":
    principal()
