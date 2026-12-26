"""Roda o agendador de verdade do Render Farm com relógio simulado e captura cada mudança das tarefas."""
import hashlib
import json
import random
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / ".externo/render-farm"))
from coordinator.scheduler import Farm

CAPTURA = """
CREATE TABLE mudancas_tarefas (n INTEGER PRIMARY KEY AUTOINCREMENT, tarefa_id INTEGER, trabalho_id INTEGER, situacao TEXT, tentativa INTEGER,
  maquina_id TEXT, maquina_que_falhou TEXT, erro TEXT, quadro_inicial INTEGER, quadro_final INTEGER, instante REAL);
CREATE TABLE relogio (agora REAL);
INSERT INTO relogio VALUES (0);
CREATE TRIGGER captura AFTER UPDATE OF status ON tasks WHEN OLD.status IS NOT NEW.status BEGIN
  INSERT INTO mudancas_tarefas (tarefa_id, trabalho_id, situacao, tentativa, maquina_id, maquina_que_falhou, erro, quadro_inicial, quadro_final, instante)
  VALUES (NEW.id, NEW.job_id, NEW.status, NEW.attempts, NEW.worker_id, NEW.last_failed_worker, NEW.error, NEW.frame_start, NEW.frame_end, (SELECT agora FROM relogio));
END;
"""
ERROS = ["Blender ficou sem memória de vídeo", "arquivo de textura não encontrado", "Blender fechou com código 11", "tempo esgotado ao enviar o quadro"]


def texto(t: float) -> str:
    return datetime.fromtimestamp(t, UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def principal() -> None:
    cenario = json.loads((RAIZ / "fontes/cenario.json").read_text())
    sorte = random.Random(cenario["semente"])
    inicio = datetime.fromisoformat(cenario["inicio"]).replace(tzinfo=UTC)
    fim = datetime.fromisoformat(cenario["fim"]).replace(tzinfo=UTC)
    agora = inicio.timestamp()
    farm = Farm(clock=lambda: agora, lease_ttl=1e9, offline_after=1e9)
    farm.db.executescript(CAPTURA)
    maquinas = {farm.register_worker(m["nome"]): m for m in cenario["maquinas"]}
    destino = RAIZ / "dados/chegada/render"
    for antigo in destino.rglob("*.jsonl"):
        antigo.unlink()
    marca = 0

    def gravar(tabela: str, quando: float, linhas: list[dict]) -> None:
        if not linhas:
            return
        extraido = texto(quando)
        lote = hashlib.sha256(f"render.{tabela}.{extraido}".encode()).hexdigest()[:10]
        pasta = destino / tabela
        pasta.mkdir(parents=True, exist_ok=True)
        with (pasta / f"{extraido[:7]}.jsonl").open("a") as f:
            for linha in linhas:
                f.write(json.dumps({"_extraido_em": extraido, "_lote": lote, **linha}, ensure_ascii=False) + "\n")

    def relogio(t: float) -> None:
        nonlocal agora
        agora = t
        farm.db.execute("UPDATE relogio SET agora = ?", (t,))

    nomes = {i: m["nome"] for i, m in maquinas.items()}
    dia = inicio
    while dia < fim:
        if dia.weekday() < 6 and sorte.random() < 0.62:
            relogio((dia + timedelta(hours=12 + sorte.random() * 6)).timestamp())
            cena = sorte.choice(cenario["cenas"])
            total = cena["quadros"]
            farm.create_job(cena["nome"], 1, total, chunk=5, simulate=True)
            livres = [(agora + k, w) for k, w in enumerate(maquinas)]
            while livres:
                livres.sort()
                t, w = livres.pop(0)
                relogio(t)
                tarefa = farm.lease(w)
                if tarefa is None:
                    if farm.db.execute("SELECT 1 FROM tasks WHERE status = 'leased'").fetchone():
                        livres.append((t + 20, w))
                    continue
                m = maquinas[w]
                ruim = m["falha"] * (4 if m.get("quebra_em", "9") <= dia.date().isoformat() < m.get("conserta_em", "9") else 1)
                passou = t
                falhou = sorte.random() < ruim
                quadros = range(tarefa["frame_start"], tarefa["frame_end"] + 1)
                parar = sorte.choice(list(quadros)) if falhou else None
                for q in quadros:
                    segundos = cena["segundos"] * m["ritmo"] * sorte.uniform(0.8, 1.25)
                    passou += segundos
                    relogio(passou)
                    if q == parar:
                        farm.fail(tarefa["task_id"], tarefa["token"], sorte.choice(ERROS))
                        break
                    farm.add_frame(tarefa["task_id"], tarefa["token"], q, f"{q:04}.png", segundos)
                else:
                    farm.complete(tarefa["task_id"], tarefa["token"])
                livres.append((passou + 4, w))
        fechamento = (dia + timedelta(days=1, hours=12)).timestamp()
        linhas = [dict(r) for r in farm.db.execute("SELECT * FROM mudancas_tarefas WHERE n > ? ORDER BY n", (marca,))]
        if linhas:
            marca = linhas[-1]["n"]
            for x in linhas:
                x["instante"] = texto(x["instante"])
            gravar("mudancas_tarefas", fechamento, linhas)
        dia += timedelta(days=1)
    gravar("trabalhos", fim.timestamp(), [{"trabalho_id": r["id"], "cena": r["name"], "situacao": r["status"], "criado_em": texto(r["created_at"]),
                                          "terminado_em": r["finished_at"] and texto(r["finished_at"])} for r in farm.db.execute("SELECT * FROM jobs")])
    gravar("maquinas", fim.timestamp(), [{"maquina_id": i, "maquina": n, "placa": maquinas[i]["placa"]} for i, n in nomes.items()])
    print(f"{marca} mudanças de tarefa no Render Farm")


principal()
