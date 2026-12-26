import { mkdirSync, rmSync, writeFileSync, appendFileSync } from 'node:fs';
import { createHash } from 'node:crypto';

export type Linha = Record<string, unknown>;
export const DIA = 86_400_000;
export const iso = (t: number) => new Date(t).toISOString();

export function sorteio(semente: number) {
  let a = semente >>> 0;
  const rnd = () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
  const poisson = (m: number): number => {
    if (m > 40) return Math.max(0, Math.round(m + Math.sqrt(m) * (rnd() + rnd() + rnd() + rnd() - 2) * 1.73));
    let k = 0, p = Math.exp(-m), s = p, u = rnd();
    while (u > s && k < 400) { k++; p *= m / k; s += p; }
    return k;
  };
  return { rnd, poisson, um: <T>(l: readonly T[]) => l[Math.floor(rnd() * l.length)]! };
}

/** Escreve na camada de chegada: um arquivo por tabela e mês, só acrescentando, com a hora e o lote de cada extração. */
export class Chegada {
  private espera = new Map<string, string[]>();
  constructor(private raiz: string) { rmSync(raiz, { recursive: true, force: true }); }
  gravar(fonte: string, tabela: string, quando: number, linhas: Linha[]) {
    const extraido = iso(quando), lote = createHash('sha256').update(`${fonte}.${tabela}.${extraido}`).digest('hex').slice(0, 10);
    const arquivo = `${this.raiz}/${fonte}/${tabela}/${extraido.slice(0, 7)}.jsonl`, fila = this.espera.get(arquivo) ?? [];
    for (const l of linhas) fila.push(JSON.stringify({ _extraido_em: extraido, _lote: lote, ...l }));
    this.espera.set(arquivo, fila);
  }
  fechar(): number {
    let n = 0;
    for (const [arquivo, linhas] of this.espera) {
      mkdirSync(arquivo.slice(0, arquivo.lastIndexOf('/')), { recursive: true });
      writeFileSync(arquivo, '');
      for (let i = 0; i < linhas.length; i += 5000) appendFileSync(arquivo, linhas.slice(i, i + 5000).join('\n') + '\n');
      n += linhas.length;
    }
    this.espera.clear();
    return n;
  }
}
