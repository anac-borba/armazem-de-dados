import { Monitor } from '../.externo/monitor-de-erros/src/store.ts';
import { Chegada, DIA, iso, sorteio } from './bruto.ts';
import { lerErros, lerEventos, lerProjetos } from './monitor.ts';
import { lerGuias, lerModulos, lerUso, responder, type Uso } from './corpora.ts';
import { lerEstabelecimentos, lerTransacoes, transacoesEm } from './cora.ts';
import { simularAcessos } from './acessos.ts';
import cenario from './cenario.json' with { type: 'json' };

const INICIO = Date.parse(cenario.inicio + 'T03:00:00Z'), FIM = Date.parse(cenario.fim + 'T03:00:00Z');
const ESCALA = Number(process.env.ESCALA ?? 1), HORA = 3_600_000, LEITURA = Math.round(HORA / Math.max(1, ESCALA));
const { rnd, poisson, um } = sorteio(cenario.semente);
const chegada = new Chegada('dados/chegada');

const UA = {
  chrome: 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36',
  edge: 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36 Edg/131.0',
  safari: 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.1 Mobile/15E148 Safari/604.1',
  firefox: 'Mozilla/5.0 (X11; Linux x86_64; rv:133.0) Gecko/20100101 Firefox/133.0',
  android: 'Mozilla/5.0 (Linux; Android 15; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Mobile Safari/537.36',
};
const MOVIMENTO = [2, 1, 1, 1, 1, 2, 5, 12, 28, 34, 33, 26, 18, 27, 33, 32, 28, 20, 10, 7, 6, 5, 4, 3];
const somaMovimento = MOVIMENTO.reduce((a, b) => a + b, 0);
const horaDoDia = () => { let r = rnd() * somaMovimento, h = 0; while ((r -= MOVIMENTO[h]!) > 0 && h < 23) h++; return h; };
const semana = (t: number) => { const d = new Date(t - 3 * HORA).getUTCDay(); return d === 0 ? 0.25 : d === 6 ? 0.55 : 1; };

interface Defeito { projeto: number; tipo: string; mensagem: string; lugar: string; modulo: string; porDia: number; nasce: number; corrige: number; volta: number; aparelhos: string[] }
const defeitos: Defeito[] = [];
cenario.projetos.forEach((p, projeto) => p.versoes.forEach((v, i) => {
  const nasce = Date.parse(v.em + 'T14:00:00Z');
  const quantos = v.defeitos ?? 1 + Math.floor(rnd() * 3);
  for (let k = 0; k < quantos; k++) {
    const modulo = v.modulo && k === 0 ? v.modulo : um(p.modulos), [tipo, mensagem] = um(cenario.falhas[modulo as keyof typeof cenario.falhas]) as [string, string];
    if (defeitos.some((d) => d.projeto === projeto && d.mensagem === mensagem)) continue;
    const grave = v.modulo && k === 0;
    const demora = (grave ? 2.2 : 3 + 26 * rnd() ** 2) * DIA;
    const depois = p.versoes.slice(i + 1).map((x) => Date.parse(x.em + 'T14:00:00Z')).find((t) => t > nasce + demora) ?? Infinity;
    const nunca = !grave && rnd() < 0.16;
    defeitos.push({ projeto, tipo, mensagem, lugar: `${modulo}.${(1e8 * rnd()).toString(16).slice(0, 6)}.js`, modulo, nasce, porDia: grave ? 260 : 4 + 34 * rnd() ** 2,
      corrige: nunca ? Infinity : grave ? nasce + demora : depois, volta: !grave && rnd() < 0.18 && depois < Infinity ? depois + (6 + 20 * rnd()) * DIA : Infinity,
      aparelhos: rnd() < 0.2 ? ['safari'] : ['chrome', 'chrome', 'chrome', 'safari', 'android', 'edge', 'firefox'] });
  }
}));

let agora = INICIO;
const monitor = new Monitor(':memory:', () => {}, () => agora, 'simulacao');
const chaves = cenario.projetos.map((p) => monitor.createProject(p.nome, `https://${p.endereco}`).key);
const versaoEm = (p: number, t: number) => cenario.projetos[p]!.versoes.filter((v) => Date.parse(v.em + 'T14:00:00Z') <= t).at(-1)?.versao ?? null;

const errosPorModuloDia = new Map<string, number>(), somar = (k: string) => errosPorModuloDia.set(k, (errosPorModuloDia.get(k) ?? 0) + 1);
const mudancas: Array<{ t: number; fazer: () => void }> = [], conhecidos = new Map<Defeito, number>();
let marca = 0, eventos = 0, ultimaLeitura = INICIO;

function extrair(t: number) {
  const r = lerEventos(monitor.db, marca);
  const linhas = r.linhas.flatMap((l) => {
    const x = rnd();
    if (x < 0.0009) return [{ ...l, ocorrido_em: Number(l.ocorrido_em) + 400 * DIA }];
    if (x < 0.0017) return [{ ...l, erro_id: null }];
    if (x < 0.0023) return [{ ...l, projeto_id: 99 }];
    return x < 0.012 ? [l, l] : [l];
  });
  if (linhas.length) chegada.gravar('monitor', 'eventos', t, linhas);
  marca = r.marca;
  const erros = lerErros(monitor.db, ultimaLeitura);
  if (erros.length) chegada.gravar('monitor', 'erros', t, erros);
  ultimaLeitura = t;
}

chegada.gravar('monitor', 'projetos', INICIO, lerProjetos(monitor.db));
chegada.gravar('monitor', 'versoes', INICIO, cenario.projetos.flatMap((p, i) => p.versoes.map((v) => ({ projeto_id: i + 1, versao: v.versao, publicada_em: Date.parse(v.em + 'T14:00:00Z') }))));

for (let dia = INICIO; dia < FIM; dia += DIA) {
  const fila: Array<{ t: number; d: Defeito }> = [];
  for (const d of defeitos) {
    const vivo = (dia + DIA > d.nasce && dia < d.corrige) || dia >= d.volta;
    if (!vivo) continue;
    const n = poisson(d.porDia * semana(dia) * ESCALA * (dia >= d.volta ? 0.5 : 1));
    for (let i = 0; i < n; i++) {
      const t = dia + horaDoDia() * HORA + Math.floor(rnd() * HORA);
      if ((t >= d.nasce && t < d.corrige) || t >= d.volta) fila.push({ t, d });
    }
  }
  for (const d of defeitos) if (d.corrige >= dia && d.corrige < dia + DIA) mudancas.push({ t: d.corrige, fazer: () => { const id = conhecidos.get(d); if (id) monitor.setStatus(id, 'resolved'); } });
  fila.sort((a, b) => a.t - b.t);
  let proxima = dia + LEITURA;
  const passar = (t: number) => {
    while (proxima <= t) { aplicar(proxima); agora = proxima; extrair(proxima); proxima += LEITURA; }
    aplicar(t);
  };
  const aplicar = (t: number) => { for (let m; (m = mudancas.findIndex((x) => x.t <= t)) >= 0;) { const [x] = mudancas.splice(m, 1); agora = x!.t; x!.fazer(); } };
  for (const { t, d } of fila) {
    passar(t); agora = t;
    const r = monitor.ingest(chaves[d.projeto]!, { type: d.tipo, message: d.mensagem, stack: `${d.tipo}: ${d.mensagem}\n    at ${d.modulo} (https://${cenario.projetos[d.projeto]!.endereco}/${d.lugar}:1:${100 + d.mensagem.length})`,
      release: versaoEm(d.projeto, t) ?? undefined, user: `pessoa-${Math.floor(rnd() ** 1.5 * 900)}`, tags: { modulo: d.modulo } }, UA[um(d.aparelhos) as keyof typeof UA]);
    conhecidos.set(d, r.issueId); eventos++;
    somar(`${iso(t - 3 * HORA).slice(0, 10)}|${d.modulo}`);
  }
  passar(dia + DIA);
}

let usos = 0;
for (let dia = INICIO; dia < FIM; dia += DIA) {
  const data = iso(dia).slice(0, 10), linhas: Uso[] = [];
  const perguntar = (texto: string, guiaCerto: string | null) => {
    const t = dia + horaDoDia() * HORA + Math.floor(rnd() * HORA), r = responder(texto);
    linhas.push({ type: 'ask', at: iso(t), query: texto, confidence: r.confianca });
    if (r.guia && rnd() < 0.35) linhas.push({ type: 'open', at: iso(t + 20_000), guideId: r.guia });
    if (rnd() < 0.42) {
      const certo = r.guia === guiaCerto && guiaCerto !== null, dificil = cenario.guiasFracos.includes(r.guia ?? '');
      linhas.push({ type: 'feedback', at: iso(t + 90_000), query: texto, value: rnd() < (certo ? (dificil ? 0.45 : 0.9) : 0.08) ? 'up' : 'down' });
    }
  };
  for (const [modulo, lista] of Object.entries(cenario.perguntas)) {
    const erros = errosPorModuloDia.get(`${data}|${modulo}`) ?? 0;
    const n = poisson(lista.porDia * semana(dia) + erros * 0.09);
    for (let i = 0; i < n; i++) { const p = um(lista.textos); perguntar(p[0]!, p[1] ?? null); }
  }
  linhas.sort((a, b) => a.at.localeCompare(b.at));
  if (linhas.length) chegada.gravar('corpora', 'uso', dia + DIA, lerUso(linhas, 'simulacao'));
  usos += linhas.length;
}
chegada.gravar('corpora', 'guias', INICIO, lerGuias());
chegada.gravar('corpora', 'modulos', INICIO, lerModulos());

for (let dia = INICIO + 7 * DIA; dia <= FIM; dia += 7 * DIA) {
  const txs = transacoesEm(dia + 9 * HORA), hoje = iso(dia).slice(0, 10);
  const mudou = Object.fromEntries(cenario.categoriasCorrigidas.filter((m) => m.em <= hoje).map((m) => [m.estabelecimento, m.categoria]));
  chegada.gravar('cora', 'transacoes', dia, lerTransacoes(txs));
  chegada.gravar('cora', 'estabelecimentos', dia, lerEstabelecimentos(txs, mudou));
}
const acessos = simularAcessos(chegada, INICIO, FIM);
console.log(`${eventos} erros no Monitor, ${acessos} acessos ao painel dele, ${usos} usos do Corpora, ${chegada.fechar()} linhas na chegada`);
