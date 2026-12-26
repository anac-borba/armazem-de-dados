import { demoData } from '../.externo/cora/lib/demo.ts';
import type { Linha } from './bruto.ts';

type Transacao = ReturnType<typeof demoData>['transactions'][number];

/** Roda a demonstração do Cora como se hoje fosse outro dia. */
export function transacoesEm(quando: number): Transacao[] {
  const DataReal = Date;
  class DataFixa extends DataReal {
    constructor(...a: unknown[]) { if (a.length) super(...(a as [number])); else super(quando); }
    static now() { return quando; }
  }
  globalThis.Date = DataFixa as DateConstructor;
  try { return demoData().transactions; } finally { globalThis.Date = DataReal; }
}

/** O número da transação muda a cada leitura, então a chave é o conteúdo mais a posição entre iguais. */
export function lerTransacoes(txs: Transacao[]): Linha[] {
  const vezes = new Map<string, number>();
  return txs.map((t) => {
    const base = [t.date, t.desc, t.amount, t.dir, t.account].join('|'), n = (vezes.get(base) ?? 0) + 1;
    vezes.set(base, n);
    return { transacao_id: `${base}|${n}`, data: t.date, estabelecimento: t.key, descricao: t.desc, valor: t.amount, sentido: t.dir === 'in' ? 'entrada' : 'saida',
      conta: t.account === 'card' ? 'cartao' : 'banco', meio: t.method, natureza: { expense: 'gasto', income: 'receita', internal: 'interna' }[t.kind],
      situacao: t.status === 'PENDING' ? 'prevista' : 'lancada', parcela: t.inst?.n ?? null, parcelas: t.inst?.total ?? null };
  });
}

/** Retrato da categoria de cada estabelecimento no dia da leitura. `mudancas` são as correções feitas pela pessoa no app. */
export function lerEstabelecimentos(txs: Transacao[], mudancas: Record<string, string>): Linha[] {
  const vistos = new Map<string, Linha>();
  for (const t of txs) if (t.kind !== 'internal') vistos.set(t.key, { estabelecimento: t.key, nome: t.desc, categoria: mudancas[t.key] ?? t.category ?? 'Sem categoria' });
  return [...vistos.values()];
}
