import type { ReactNode } from "react";
import { Link } from "react-router";

import { AlertIcon, ChartIcon, CheckIcon, DocumentIcon, LayersIcon, SearchIcon, ShieldIcon } from "../../components/ui/icons";
import { Badge, Card } from "../../components/ui/primitives";

/**
 * Explication de la démarche, tirée des décisions d'architecture du dépôt
 * (docs/adr, docs/ARCHITECTURE.md). Contenu statique : à tenir à jour avec ces documents.
 */

const PIPELINE: { title: string; body: string; detail: string }[] = [
  {
    title: "PDF publié",
    body: "Les états financiers déposés par la société et mis en ligne par la BVMT.",
    detail: "Couche texte ou scan",
  },
  {
    title: "Lecture par position",
    body: "Chaque mot est lu avec sa boîte. L'en-tête des exercices définit les colonnes.",
    detail: "pdfplumber · Tesseract",
  },
  {
    title: "Contrôles",
    body: "Unité lue (dinars, milliers), bilan qui s'équilibre ; sinon la confiance baisse.",
    detail: "Actif = passif + capitaux propres",
  },
  {
    title: "Base structurée",
    body: "Poste normalisé, exercice, montant en dinars, page et intitulé d'origine.",
    detail: "SQLite · PostgreSQL",
  },
  {
    title: "Outils",
    body: "Chiffre, ratio, comparaison, recherche : chaque résultat porte une référence [n].",
    detail: "get_figure · compute_ratio · compare",
  },
  {
    title: "Agent encadré",
    body: "Le modèle choisit les outils et rédige. Le code contrôle avant et après.",
    detail: "Boucle écrite à la main",
  },
];

const GUARDRAILS: { when: string; title: string; body: string }[] = [
  {
    when: "Avant le modèle",
    title: "Demande de conseil refusée",
    body: "Une demande de conseil d'achat ou de vente, en français, en arabe ou en derja, reçoit un refus sans appel au modèle.",
  },
  {
    when: "Après le modèle",
    title: "Réponse relue",
    body: "Une réponse qui recommande d'acheter ou de vendre est remplacée par le refus.",
  },
  {
    when: "Après le modèle",
    title: "Nombres vérifiés",
    body: "Chaque nombre de la réponse doit figurer dans les résultats d'outils. Sinon, il est signalé à l'utilisateur et compté dans l'évaluation.",
  },
];

const LAYERS: { name: string; role: string }[] = [
  { name: "interfaces", role: "API FastAPI et ligne de commande ; l'interface web appelle l'API" },
  { name: "application", role: "cas d'usage : ingestion, finance, recherche, agent, évaluation" },
  { name: "extraction", role: "PDF vers chiffres : texte ou OCR, colonnes, unités, contrôles" },
  { name: "domaine", role: "postes, ratios, garde-fous ; ne dépend de rien" },
  { name: "infrastructure", role: "adaptateurs des ports : SQLAlchemy, BM25, client LLM" },
];

const STACK = {
  "Back-end": ["Python", "FastAPI", "SQLAlchemy 2", "pdfplumber", "Tesseract", "BM25", "LLM compatible OpenAI (Groq)"],
  "Front-end": ["React", "TypeScript strict", "Vite", "Tailwind CSS", "TanStack Query", "React Router", "Recharts"],
  Qualité: ["pytest", "PDF de test générés", "LLM scénarisé", "Vitest", "Testing Library", "ESLint", "Ruff"],
};

function Section({ id, eyebrow, title, children }: { id: string; eyebrow: string; title: string; children: ReactNode }) {
  return (
    <section aria-labelledby={id} className="border-t border-line py-12 first:border-t-0 first:pt-0">
      <p className="text-xs font-medium tracking-[0.16em] text-accent uppercase">{eyebrow}</p>
      <h2 id={id} className="mt-2 font-serif text-2xl tracking-tight text-ink">
        {title}
      </h2>
      <div className="mt-6">{children}</div>
    </section>
  );
}

function Pipeline() {
  return (
    <ol className="grid gap-3 md:grid-cols-3 xl:grid-cols-6 xl:gap-5">
      {PIPELINE.map((step, i) => (
        <li key={step.title} className="relative">
          <Card className="flex h-full flex-col p-4">
            <span className="flex size-7 items-center justify-center rounded-full bg-accent-soft text-xs font-semibold text-accent-strong tabular-nums">
              {i + 1}
            </span>
            <p className="mt-3 text-sm font-semibold text-ink">{step.title}</p>
            <p className="mt-1 text-sm leading-relaxed text-muted">{step.body}</p>
            <p className="mt-auto pt-3 font-mono text-[0.7rem] text-ink-soft">{step.detail}</p>
          </Card>
          {i < PIPELINE.length - 1 && (
            <span
              aria-hidden="true"
              className="absolute top-1/2 -right-5 z-10 hidden w-5 -translate-y-1/2 justify-center text-sm text-line-strong xl:flex"
            >
              →
            </span>
          )}
        </li>
      ))}
    </ol>
  );
}

/** Illustration de l'ADR 0002 avec une ligne du bilan bancaire de test (pdf_factory.py). */
function PositionExample() {
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <Card className="p-5">
        <p className="text-xs font-medium text-muted">Texte brut de la ligne</p>
        <p className="mt-3 rounded-lg bg-sunken px-4 py-3 font-mono text-sm text-ink">
          Caisse et avoirs auprès de la BCT … A1 665 693 193 170
        </p>
        <p className="mt-3 text-sm leading-relaxed text-muted">
          Un seul nombre ? Ou 665 693 et 193 170 ? Et « A1 », une note ou un montant ? Sans la position des mots, la lecture
          est ambiguë.
        </p>
      </Card>
      <Card className="p-5">
        <p className="text-xs font-medium text-muted">Lecture par colonnes</p>
        <table className="mt-3 w-full text-sm">
          <thead>
            <tr className="text-left text-xs text-muted">
              <th className="pb-2 font-medium">Poste</th>
              <th className="pb-2 font-medium">Note</th>
              <th className="pb-2 text-right font-medium">déc.-24</th>
              <th className="pb-2 text-right font-medium">déc.-23</th>
            </tr>
          </thead>
          <tbody>
            <tr className="border-t border-line">
              <td className="py-2 text-ink">Caisse et avoirs BCT</td>
              <td className="py-2 font-mono text-xs text-muted">A1</td>
              <td className="py-2 text-right tabular-nums">
                <mark className="rounded bg-accent-soft px-1 text-ink">665 693</mark>
              </td>
              <td className="py-2 text-right text-ink-soft tabular-nums">193 170</td>
            </tr>
          </tbody>
        </table>
        <p className="mt-3 text-sm leading-relaxed text-muted">
          La ligne d'en-tête qui porte les dates définit les colonnes ; chaque morceau de montant va dans la colonne la plus
          proche. La même logique sert aux scans, dont l'OCR donne aussi une boîte par mot.
        </p>
      </Card>
    </div>
  );
}

function Comparison() {
  const rows: [string, string, string][] = [
    ["Où vivent les chiffres", "dans des passages de texte", "dans une table : poste, exercice, montant, page"],
    ["Qui lit le tableau", "le modèle, à chaque question", "le code, une fois, à l'ingestion"],
    ["Qui calcule un ratio", "le modèle", "le code, formule affichée"],
    ["Vérification", "difficile", "lien vers la page du PDF, nombres contrôlés"],
  ];
  return (
    <Card className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-line text-left text-xs text-muted">
            <th scope="col" className="px-5 py-3 font-medium" />
            <th scope="col" className="px-5 py-3 font-medium">
              RAG classique
            </th>
            <th scope="col" className="px-5 py-3 font-medium text-accent-strong">
              LedgerLens
            </th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {rows.map(([what, rag, ours]) => (
            <tr key={what}>
              <th scope="row" className="px-5 py-3 text-left font-medium text-ink">
                {what}
              </th>
              <td className="px-5 py-3 text-muted">{rag}</td>
              <td className="px-5 py-3 text-ink">
                <span className="inline-flex items-start gap-1.5">
                  <CheckIcon className="mt-0.5 size-3.5 shrink-0 text-accent" />
                  {ours}
                </span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </Card>
  );
}

export function MethodPage() {
  return (
    <article className="pb-10">
      <header className="pb-12">
        <p className="text-xs font-medium tracking-[0.16em] text-accent uppercase">Méthode</p>
        <h1 className="mt-3 max-w-3xl font-serif text-4xl leading-tight tracking-tight text-ink">
          Aucun chiffre ne vient du modèle de langage.
        </h1>
        <p className="mt-4 max-w-2xl text-[0.95rem] leading-relaxed text-muted">
          Les montants sont extraits des PDF, contrôlés et enregistrés avec leur page source. Les ratios sont calculés par le
          code. Le modèle de langage choisit les outils à appeler et rédige la réponse, encadré par des contrôles écrits en
          code.
        </p>
        <div className="mt-6 flex flex-wrap gap-2">
          <Link
            to="/"
            className="inline-flex h-9 items-center rounded-lg bg-accent px-4 text-sm font-medium text-accent-ink hover:bg-accent-strong"
          >
            Essayer l'assistant
          </Link>
          <Link
            to="/societes"
            className="inline-flex h-9 items-center rounded-lg border border-line bg-surface px-4 text-sm font-medium text-ink hover:bg-sunken"
          >
            Voir les chiffres d'une société
          </Link>
        </div>
      </header>

      <Section id="pipeline" eyebrow="Parcours d'un chiffre" title="Du PDF publié à la réponse citée">
        <Pipeline />
      </Section>

      <Section id="position" eyebrow="Extraction" title="Lire un tableau par la position des mots">
        <PositionExample />
      </Section>

      <Section id="guardrails" eyebrow="Garde-fous" title="Trois contrôles en code autour du modèle">
        <div className="grid gap-4 md:grid-cols-3">
          {GUARDRAILS.map((g) => (
            <Card key={g.title} className="p-5">
              <Badge tone={g.when.startsWith("Avant") ? "accent" : "neutral"}>{g.when}</Badge>
              <p className="mt-3 flex items-center gap-2 text-sm font-semibold text-ink">
                {g.title.startsWith("Nombres") ? (
                  <AlertIcon className="size-4 text-accent" />
                ) : (
                  <ShieldIcon className="size-4 text-accent" />
                )}
                {g.title}
              </p>
              <p className="mt-2 text-sm leading-relaxed text-muted">{g.body}</p>
            </Card>
          ))}
        </div>
        <p className="mt-4 max-w-3xl text-sm leading-relaxed text-muted">
          Une consigne donnée au modèle est généralement suivie, mais pas toujours. Or un conseil d'investissement relève de
          professionnels agréés, et un chiffre inventé ruine la confiance : ces règles sont donc testables sans modèle.
        </p>
      </Section>

      <Section id="rag" eyebrow="Choix d'architecture" title="Pourquoi pas un RAG classique">
        <Comparison />
        <p className="mt-4 max-w-3xl text-sm leading-relaxed text-muted">
          Le texte des pages reste indexé (BM25) pour les questions qualitatives : explications des notes, méthodes
          comptables.
        </p>
      </Section>

      <Section id="architecture" eyebrow="Code" title="Une architecture hexagonale">
        <div className="grid gap-6 lg:grid-cols-[1fr_1.1fr]">
          <ol className="space-y-2">
            {LAYERS.map((layer) => (
              <li key={layer.name}>
                <Card className="flex items-start gap-3 px-4 py-3">
                  <LayersIcon className="mt-0.5 size-4 shrink-0 text-accent" />
                  <div>
                    <p className="font-mono text-sm font-semibold text-ink">{layer.name}</p>
                    <p className="text-sm text-muted">{layer.role}</p>
                  </div>
                </Card>
              </li>
            ))}
          </ol>
          <div className="space-y-5">
            <p className="text-sm leading-relaxed text-muted">
              Une couche ne dépend que des couches plus internes. Les cas d'usage dépendent de <em>ports</em> (dépôts,
              index de recherche, client de modèle) ; les implémentations concrètes sont assemblées en un seul endroit.
              Passer de SQLite à PostgreSQL, ou de BM25 à une recherche vectorielle, ne touche pas la logique métier.
            </p>
            {Object.entries(STACK).map(([group, items]) => (
              <div key={group}>
                <p className="text-xs font-medium text-muted">{group}</p>
                <ul className="mt-2 flex flex-wrap gap-1.5">
                  {items.map((item) => (
                    <li key={item}>
                      <Badge>{item}</Badge>
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        </div>
      </Section>

      <Section id="tests" eyebrow="Vérification" title="Ce qui est testé, et comment">
        <div className="grid gap-4 md:grid-cols-3">
          {[
            {
              icon: DocumentIcon,
              title: "Extraction",
              body: "Sur des PDF générés qui imitent ceux de la BVMT : une société en dinars, une banque en milliers, et un scan lu par OCR.",
            },
            {
              icon: ChartIcon,
              title: "Exactitude",
              body: "Comparaison avec la note annuelle de la Bourse, avec une tolérance égale à l'arrondi de l'unité du document.",
            },
            {
              icon: SearchIcon,
              title: "Agent et interface",
              body: "Agent testé avec un modèle scénarisé, API avec le client de test FastAPI, interface avec Vitest. Aucun test n'appelle le réseau.",
            },
          ].map(({ icon: Icon, title, body }) => (
            <Card key={title} className="p-5">
              <Icon className="size-5 text-accent" />
              <p className="mt-3 text-sm font-semibold text-ink">{title}</p>
              <p className="mt-1 text-sm leading-relaxed text-muted">{body}</p>
            </Card>
          ))}
        </div>
      </Section>

      <Section id="limits" eyebrow="Honnêtement" title="Limites connues et suite du projet">
        <div className="grid gap-6 md:grid-cols-2">
          <div>
            <p className="text-sm font-semibold text-ink">Limites</p>
            <ul className="mt-3 space-y-2 text-sm leading-relaxed text-muted">
              <li>Mises en page atypiques : tableaux sur deux pages, colonnes très serrées.</li>
              <li>États financiers des assurances : pas encore pris en charge.</li>
              <li>Détection du conseil par motifs : elle peut se tromper ; le jeu de questions en mesure le taux.</li>
            </ul>
          </div>
          <div>
            <p className="text-sm font-semibold text-ink">Suite</p>
            <ul className="mt-3 space-y-2 text-sm leading-relaxed text-muted">
              <li>Mesurer l'exactitude sur les vrais PDF de la BVMT (Tunindex20, 2023 à 2025).</li>
              <li>Recherche vectorielle multilingue (bge-m3, pgvector) fusionnée avec BM25.</li>
              <li>Jeu de questions annotées, y compris en derja, et élargissement aux sociétés cotées.</li>
            </ul>
          </div>
        </div>
      </Section>
    </article>
  );
}
