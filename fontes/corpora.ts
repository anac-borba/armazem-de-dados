import { createHash } from 'node:crypto';
import { confidence, SearchIndex } from '../.externo/corpora/web/src/lib/search.ts';
import { categories, guides } from '../.externo/corpora/web/src/data/guides.ts';
import type { Linha } from './bruto.ts';

export { categories, guides };
export interface Uso { type: 'ask' | 'open' | 'feedback'; at: string; query?: string; confidence?: number; guideId?: string; value?: 'up' | 'down' }

const indice = new SearchIndex(guides);
const memoria = new Map<string, { guia: string | null; confianca: number }>();

/** A resposta vem da busca de verdade do Corpora, não de um sorteio. */
export function responder(pergunta: string) {
  let r = memoria.get(pergunta);
  if (!r) {
    const achados = indice.search(pergunta);
    memoria.set(pergunta, (r = { guia: achados[0]?.guide.id ?? null, confianca: confidence(pergunta, achados) }));
  }
  return r;
}

const area = new Map(guides.map((g) => [g.id, g.category]));

/** Extração do Corpora. O texto da pergunta pode ter dados de cliente, então só a marca dele sai da origem. */
export function lerUso(eventos: Uso[], sal: string): Linha[] {
  return eventos.map((e) => {
    const guia = e.guideId ?? (e.query ? responder(e.query).guia : null);
    return { tipo: { ask: 'pergunta', open: 'abertura', feedback: 'avaliacao' }[e.type], ocorrido_em: e.at,
      pergunta_marca: e.query ? createHash('sha256').update(sal + e.query).digest('hex').slice(0, 16) : null,
      confianca: e.confidence ?? null, guia_id: guia, modulo: guia ? area.get(guia) ?? null : null, avaliacao: e.value === 'up' ? 1 : e.value === 'down' ? -1 : null };
  });
}

export const lerGuias = (): Linha[] => guides.map((g) => ({ guia_id: g.id, titulo: g.title, modulo: g.category, atualizado_em: g.updatedAt }));
export const lerModulos = (): Linha[] => categories.map((c) => ({ modulo: c.id, nome: c.name }));
