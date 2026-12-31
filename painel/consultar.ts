import { AsyncDuckDB, ConsoleLogger, LogLevel, type AsyncDuckDBConnection } from "@duckdb/duckdb-wasm";

interface Coluna { nome: string; tipo: string; descricao: string }
interface Tabela { nome: string; descricao: string; linhas: number; colunas: Coluna[] }

const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const MAXIMO = 200;
const texto = $<HTMLTextAreaElement>("sql"), botao = $<HTMLButtonElement>("rodar"), aviso = $("aviso"), saida = $("saida");
const no = (tag: string, conteudo = "", classe = "") => { const e = document.createElement(tag); e.textContent = conteudo; if (classe) e.className = classe; return e; };
const erro = (e: unknown) => String((e as Error)?.message ?? e).replace(/^(Error: )+/, "").split("\n\n")[0]!;

let conexao: Promise<AsyncDuckDBConnection> | undefined;

async function abrir(): Promise<AsyncDuckDBConnection> {
  const local = (nome: string) => new URL(nome, location.href).href;
  const db = new AsyncDuckDB(new ConsoleLogger(LogLevel.ERROR), new Worker(local("motor.js")));
  await db.instantiate(local("motor.wasm"));
  const tabelas: Tabela[] = await (await fetch("tabelas.json")).json(), c = await db.connect();
  await c.query("SET autoinstall_known_extensions = false; SET autoload_known_extensions = false; CREATE SCHEMA ouro");
  await Promise.all(tabelas.map(async (t) => db.registerFileBuffer(`${t.nome}.csv`, new Uint8Array(await (await fetch(`dados/${t.nome}.csv`)).arrayBuffer()))));
  for (const t of tabelas) {
    const tipos = t.colunas.map((x) => `'${x.nome}': '${x.tipo}'`).join(", ");
    await c.query(`CREATE TABLE ouro.${t.nome} AS SELECT * FROM read_csv('${t.nome}.csv', header = true, delim = ',', quote = '"', escape = '"', columns = {${tipos}})`);
    await db.dropFile(`${t.nome}.csv`);
  }
  await c.query("SET search_path = 'ouro,main'");
  return c;
}

const numerico = (tipo: string) => /INT|DOUBLE|DECIMAL|FLOAT/.test(tipo);
const casas = (v: string) => { const n = Number(v); return Number.isFinite(n) ? n.toLocaleString("pt-BR", { maximumFractionDigits: 2 }) : v; };

async function consultar(c: AsyncDuckDBConnection, sql: string) {
  const limpo = sql.trim().replace(/;\s*$/, "");
  const leitura = /^(select|with|from|values|\()/i.test(limpo);
  const forma = leitura ? (await c.query(`DESCRIBE ${limpo}`)).toArray().map((l) => ({ nome: String(l.column_name), tipo: String(l.column_type) })) : null;
  const inicio = performance.now();
  const r = await c.query(forma ? `SELECT ${forma.map((_, i) => `c${i}::VARCHAR AS c${i}`).join(", ")} FROM (${limpo}\n) t(${forma.map((_, i) => `c${i}`).join(", ")}) LIMIT ${MAXIMO + 1}` : limpo);
  const tempo = performance.now() - inicio;
  const colunas = forma ?? r.schema.fields.map((f) => ({ nome: f.name, tipo: "VARCHAR" }));
  const linhas = r.toArray().map((l) => (forma ? colunas.map((_, i) => l[`c${i}`]) : r.schema.fields.map((f) => l[f.name])).map((v) => (v == null ? null : String(v))));
  return { colunas, linhas, tempo };
}

async function rodar() {
  const sql = texto.value;
  if (!sql.trim() || botao.disabled) return;
  botao.disabled = true;
  aviso.textContent = conexao ? "Consultando" : "Carregando o banco, cerca de 9 MB";
  saida.replaceChildren();
  try {
    const c = await (conexao ??= abrir());
    aviso.textContent = "Consultando";
    const { colunas, linhas, tempo } = await consultar(c, sql), cortou = linhas.length > MAXIMO;
    const tabela = no("table"), topo = tabela.appendChild(no("thead")).appendChild(no("tr")), corpo = tabela.appendChild(no("tbody"));
    for (const x of colunas) topo.append(no("th", x.nome, numerico(x.tipo) ? "num" : ""));
    for (const l of linhas.slice(0, MAXIMO)) {
      const tr = corpo.appendChild(no("tr"));
      l.forEach((v, i) => tr.append(no("td", v === null ? "vazio" : numerico(colunas[i]!.tipo) ? casas(v) : v, v === null ? "vazio" : numerico(colunas[i]!.tipo) ? "num" : "")));
    }
    saida.append(tabela);
    aviso.textContent = `${cortou ? `As primeiras ${MAXIMO} linhas` : linhas.length === 1 ? "1 linha" : `${linhas.length} linhas`}, em ${Math.max(1, Math.round(tempo))} ms`;
  } catch (e) {
    aviso.textContent = "";
    saida.append(no("p", erro(e), "falhou"));
    await conexao?.catch(() => { conexao = undefined; });
  }
  botao.disabled = false;
}

botao.onclick = rodar;
texto.onkeydown = (e) => { if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) { e.preventDefault(); void rodar(); } };
for (const b of document.querySelectorAll<HTMLButtonElement>("[data-sql]")) b.onclick = () => { texto.value = b.dataset.sql!; void rodar(); };
