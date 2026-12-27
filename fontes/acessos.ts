import { DatabaseSync } from 'node:sqlite';
import { mkdirSync, writeFileSync } from 'node:fs';
import { Acessos } from '../.externo/monitor-de-erros/src/acessos.ts';
import { type Chegada, type Linha, DIA, iso, sorteio } from './bruto.ts';
import cenario from './cenario.json' with { type: 'json' };

const HORA = 3_600_000, MINUTO = 60_000;
const MEU = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.1 Safari/605.1.15';
const ALHEIOS = ['curl/8.9.1', 'python-requests/2.32', 'Mozilla/5.0 (X11; Linux x86_64; rv:133.0) Gecko/20100101 Firefox/133.0'];

/** Roda o registro de acessos de verdade do Monitor, com entradas normais e os ataques do cenário no meio. */
export function simularAcessos(chegada: Chegada, inicio: number, fim: number): number {
  const { rnd, um } = sorteio(cenario.semente + 1), { casa, viagens, ataques } = cenario.seguranca;
  const fila: Array<{ t: number; ip: string; ua: string; certo: boolean }> = [];
  const por = (t: number, ip: string, ua: string, certo: boolean) => fila.push({ t, ip, ua, certo });

  for (let dia = inicio; dia < fim; dia += DIA) {
    const folga = [0, 6].includes(new Date(dia).getUTCDay());
    const viagem = viagens.find((v) => { const t = Date.parse(v.em + 'T03:00:00Z'); return dia >= t && dia < t + 4 * DIA; });
    for (let k = 0; k < (folga ? 1 : 3); k++) {
      let t = dia + (9 + 12 * rnd()) * HORA;
      const ip = viagem?.ip ?? um(casa), erros = rnd() < 0.12 ? 1 + Math.floor(7 * rnd() ** 2) : 0;
      for (let e = 0; e < erros; e++, t += 20_000 * (1 + rnd())) por(t, ip, MEU, false);
      por(t, ip, MEU, true);
    }
  }
  for (const a of ataques) {
    const t0 = Date.parse(a.em + 'T18:00:00Z'), ip = (n: number) => `${a.rede}.${n % 200}.${(n * 37) % 250}`;
    if (a.regra === 'senha_em_serie') for (let t = 0; t < 40 * MINUTO; t += 2000) por(t0 + t, ip(4), ALHEIOS[0]!, false);
    if (a.regra === 'senha_espalhada') for (let n = 0; n < 240; n++) por(t0 + n * 12_000, ip(n % 60), ALHEIOS[1]!, false);
    if (a.regra === 'senha_devagar') for (let n = 0; n < 48; n++) por(t0 + n * 3 * HORA, ip(9), ALHEIOS[2]!, false);
    if (a.regra === 'entrou_depois_de_errar') { for (let n = 0; n < 36; n++) por(t0 + n * MINUTO, ip(n % 12), ALHEIOS[1]!, false); por(t0 + 38 * MINUTO, ip(7), ALHEIOS[1]!, true); }
  }
  fila.sort((a, b) => a.t - b.t);

  const db = new DatabaseSync(':memory:');
  let agora = inicio, total = 0, i = 0;
  const acessos = new Acessos(db, () => {}, () => agora);
  const mudou = db.prepare('SELECT id AS acesso_id, tipo, rede, navegador, primeiro, ultimo, vezes FROM acessos WHERE ultimo >= ? AND ultimo < ? ORDER BY id');
  for (let dia = inicio; dia < fim; dia += DIA) {
    for (; i < fila.length && fila[i]!.t < dia + DIA; i++) {
      const { t, ip, ua, certo } = fila[i]!;
      agora = Math.round(t);
      if (acessos.espera(ip)) continue;
      if (certo) acessos.entrou(ip, ua); else acessos.recusou(ip, ua);
    }
    const linhas = mudou.all(dia, dia + DIA) as Linha[];
    if (linhas.length) chegada.gravar('monitor', 'acessos', dia + DIA, linhas);
    total += linhas.length;
  }
  mkdirSync('dados', { recursive: true });
  writeFileSync('dados/gabarito.json', JSON.stringify(ataques.map((a) => ({ dia: iso(Date.parse(a.em + 'T18:00:00Z')).slice(0, 10), regra: a.regra, origem: `${a.rede}.x.x`, o_que: a.oQue })), null, 1));
  return total;
}
