/**
 * Enregistre les réponses de l'API réelle pour la démo hors ligne (src/demo/fixtures.json).
 *
 *   npm run record-demo [-- http://127.0.0.1:8000] [--force]
 *   npm run record-demo -- --only "Question exacte ?"
 *
 * Avec --only, seules les questions données sont réenregistrées dans le fichier existant,
 * et les conversations que l'interface ne propose plus en sont retirées.
 *
 * L'API doit tourner sur la base de démonstration (scripts/seed_demo.py, sociétés
 * fictives ALPHA et BEX), avec une clé de modèle de langage pour les questions.
 * Sans --force, le script refuse d'enregistrer une autre base : la démo publique
 * ne doit montrer que des données fictives.
 */
import { readFile, writeFile } from "node:fs/promises";
import path from "node:path";

import {
  DEMO_SEARCHES,
  GUARDRAIL_EXAMPLE,
  questionKey,
  requestKey,
  type DemoFixtures,
  type RecordedEvent,
} from "../src/demo/catalog";
import { alternativesAfterRefusal, starterQuestions } from "../src/features/assistant/suggestions";
import type { Company, Metrics } from "../src/lib/api/types";
import { readSse } from "../src/lib/sse/parseSse";

const args = process.argv.slice(2);
const api = (args.find((a) => /^https?:\/\//.test(a)) ?? "http://127.0.0.1:8000").replace(/\/+$/, "");
const force = args.includes("--force");
const only = args.flatMap((a, i) => (args[i - 1] === "--only" ? [a] : []));
const out = path.resolve("src/demo/fixtures.json");
const DEMO_CODES = ["ALPHA", "BEX"];
const BASES = ["auto", "individual", "consolidated"];

const fixtures: DemoFixtures = { recordedAt: new Date().toISOString(), get: {}, ask: [] };
let requests = 0;

async function get<T>(route: string, params: Record<string, string | number> = {}): Promise<T | undefined> {
  const url = new URL(api + route);
  for (const [k, v] of Object.entries(params)) url.searchParams.set(k, String(v));
  const response = await fetch(url);
  const body: unknown = await response.json();
  fixtures.get[requestKey(route, url.searchParams)] = { status: response.status, body };
  requests++;
  return response.ok ? (body as T) : undefined;
}

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

/** Erreur de débit du fournisseur de modèle (HTTP 429) : on attend et on réessaie. */
class RateLimited extends Error {}

/** Pause entre deux questions, pour rester sous la limite de jetons par minute du fournisseur. */
const PAUSE_MS = 20_000;

async function recordWithRetry(question: string, attempts = 5): Promise<void> {
  for (let i = 1; ; i++) {
    try {
      return await record(question);
    } catch (error) {
      if (!(error instanceof RateLimited) || i >= attempts) throw error;
      console.log(`limite de débit, nouvel essai dans 30 s (${i}/${attempts - 1})`);
      await sleep(30_000);
    }
  }
}

async function record(question: string): Promise<void> {
  process.stdout.write(`  question : ${question} `);
  const response = await fetch(`${api}/ask/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
    body: JSON.stringify({ question, history: [] }),
  });
  if (!response.ok || !response.body) throw new Error(`/ask/stream : HTTP ${response.status}`);
  const events: RecordedEvent[] = [];
  let last = performance.now();
  for await (const message of readSse(response.body)) {
    const now = performance.now();
    const data: unknown = JSON.parse(message.data);
    if (message.event === "error") {
      if (/\b429\b|rate limit/i.test(JSON.stringify(data))) throw new RateLimited(JSON.stringify(data));
      throw new Error(`l'agent a renvoyé une erreur : ${JSON.stringify(data)} (clé du modèle configurée ?)`);
    }
    events.push({ event: message.event, data, delayMs: Math.round(now - last) });
    last = now;
  }
  if (!events.some((e) => e.event === "answer")) throw new Error("flux terminé sans réponse");
  fixtures.ask.push({ question, events });
  console.log(`(${events.length} événements)`);
}

/** Les questions que l'interface propose : accueil, garde-fou, alternatives après un refus. */
function proposedQuestions(companies: Company[]): string[] {
  return [
    ...new Set([
      ...starterQuestions(companies),
      GUARDRAIL_EXAMPLE,
      ...alternativesAfterRefusal(GUARDRAIL_EXAMPLE, companies),
    ]),
  ];
}

/** --only : réenregistre ces questions dans le fichier existant et retire celles qui ne sont plus proposées. */
async function rerecord(questions: string[]) {
  console.log(`Réenregistrement depuis ${api}`);
  const existing = JSON.parse(await readFile(out, "utf8")) as DemoFixtures;
  const companies = (existing.get["/companies"]?.body ?? []) as Company[];
  const keep = new Set(proposedQuestions(companies).map(questionKey));
  const redo = new Set(questions.map(questionKey));
  const dropped = existing.ask.filter((c) => !keep.has(questionKey(c.question)));
  fixtures.get = existing.get;
  fixtures.ask = existing.ask.filter((c) => keep.has(questionKey(c.question)) && !redo.has(questionKey(c.question)));
  for (const c of dropped) console.log(`  retirée (plus proposée) : ${c.question}`);
  for (const [i, q] of questions.entries()) {
    if (i > 0) await sleep(PAUSE_MS);
    await recordWithRetry(q);
  }
  await writeFile(out, JSON.stringify(fixtures) + "\n", "utf8");
  console.log(`\nMis à jour : ${path.relative(process.cwd(), out)} (${fixtures.ask.length} conversations)`);
}

async function main() {
  if (only.length) return rerecord(only);
  console.log(`Enregistrement depuis ${api}`);
  await get("/health");
  const companies = (await get<Company[]>("/companies")) ?? [];
  const metrics = await get<Metrics>("/metrics");
  if (!metrics) throw new Error("/metrics indisponible");
  const codes = companies.map((c) => c.code).sort();
  if (!force && codes.join(",") !== DEMO_CODES.join(",")) {
    throw new Error(
      `l'API ne sert pas la base de démonstration (sociétés : ${codes.join(", ") || "aucune"}).\n` +
        '  Lancez-la avec $env:LEDGERLENS_DATABASE_URL="sqlite:///data/demo.db", ou passez --force.',
    );
  }

  console.log("  chiffres, ratios, comparaisons, recherches…");
  for (const company of companies) {
    for (const year of company.fiscal_years) {
      for (const basis of BASES) {
        for (const item of Object.keys(metrics.postes)) {
          await get(`/companies/${company.code}/figures/${item}`, { year, basis });
          await get(`/companies/${company.code}/figures/${item}`, { year: year - 1, basis });
        }
        for (const ratio of Object.keys(metrics.ratios)) {
          await get(`/companies/${company.code}/ratios/${ratio}`, { year, basis });
        }
      }
    }
  }

  // Toutes les sélections de sociétés, dans tous les ordres (l'ordre fixe celui des lignes).
  const selections: string[][] = [];
  const permute = (rest: string[], acc: string[]) => {
    if (acc.length) selections.push(acc);
    rest.forEach((c, i) => permute([...rest.slice(0, i), ...rest.slice(i + 1)], [...acc, c]));
  };
  permute(codes, []);
  const years = [...new Set(companies.flatMap((c) => c.fiscal_years))];
  for (const year of years) {
    for (const metric of [...Object.keys(metrics.ratios), ...Object.keys(metrics.postes)]) {
      for (const basis of BASES) {
        for (const selection of selections) {
          await get("/compare", { companies: selection.join(","), year, metric, basis });
        }
      }
    }
  }

  for (const q of DEMO_SEARCHES) {
    for (const company of [undefined, ...codes]) {
      await get("/search", company ? { q, company, k: 8 } : { q, k: 8 });
    }
  }
  console.log(`  ${requests} réponses GET enregistrées`);

  const unique = proposedQuestions(companies);
  for (const [i, q] of unique.entries()) {
    if (i > 0) await sleep(PAUSE_MS);
    await recordWithRetry(q);
  }

  await writeFile(out, JSON.stringify(fixtures) + "\n", "utf8");
  console.log(`\nÉcrit : ${path.relative(process.cwd(), out)} (${fixtures.ask.length} conversations)`);
}

main().catch((error: unknown) => {
  console.error(`\nÉchec : ${error instanceof Error ? error.message : String(error)}`);
  process.exit(1);
});
