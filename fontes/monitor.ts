import type { DatabaseSync } from 'node:sqlite';
import type { Linha } from './bruto.ts';

/**
 * Extração do Monitor de Erros. O Monitor guarda só os últimos 100 eventos de cada erro, então a leitura é
 * incremental e frequente: o armazém fica com o que a origem apaga. Pilha de chamadas e rastro de cliques não
 * saem da origem, porque nenhuma pergunta do painel precisa deles.
 */
export function lerEventos(db: DatabaseSync, marca: number): { linhas: Linha[]; marca: number } {
  const linhas = db.prepare(`SELECT e.id AS evento_id, e.issue_id AS erro_id, i.project_id AS projeto_id, e.ts AS ocorrido_em, e.release AS versao,
    e.browser AS navegador, e.os AS sistema, e.user_hash AS pessoa, e.tags AS etiquetas FROM events e JOIN issues i ON i.id = e.issue_id WHERE e.id > ? ORDER BY e.id`).all(marca) as Linha[];
  return {
    marca: linhas.length ? Number(linhas[linhas.length - 1]!.evento_id) : marca,
    linhas: linhas.map(({ etiquetas, ...l }) => ({ ...l, modulo: (JSON.parse(String(etiquetas)) as { modulo?: string }).modulo ?? null })),
  };
}

export const lerProjetos = (db: DatabaseSync) => db.prepare('SELECT id AS projeto_id, name AS nome, origin AS endereco, created_at AS criado_em FROM projects').all() as Linha[];

export const lerErros = (db: DatabaseSync, desde: number) => db.prepare(`SELECT id AS erro_id, project_id AS projeto_id, type AS tipo, message AS mensagem, culprit AS lugar, status AS situacao,
  count AS ocorrencias, first_seen AS primeira_vez, last_seen AS ultima_vez, first_release AS primeira_versao, last_release AS ultima_versao,
  resolved_in AS resolvido_na_versao, resolved_at AS resolvido_em, regressed_at AS voltou_em FROM issues
  WHERE last_seen >= ? OR resolved_at >= ? OR regressed_at >= ?`).all(desde, desde, desde) as Linha[];
