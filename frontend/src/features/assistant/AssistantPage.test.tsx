import { QueryClient } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { createMemoryRouter, RouterProvider } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { AppProviders } from "../../app/providers";
import { routes } from "../../app/router";
import type { AskAnswer, Company, Metrics } from "../../lib/api/types";

const COMPANIES: Company[] = [
  { code: "ALPHA", name: "Société Alpha Boissons", sector: "Biens de consommation", fiscal_years: [2024] },
];
const METRICS: Metrics = { postes: { resultat_net: "Résultat net de l'exercice" }, ratios: {} };

const CITATION = {
  ref: 1,
  company_code: "ALPHA",
  fiscal_year: 2024,
  basis: "consolidated",
  document: "alpha-etats-financiers-consolides-2024.pdf",
  url: "https://www.bvmt.com.tn/alpha-2024.pdf",
  page: 2,
  label: "Résultat net de l'ensemble consolidé",
  printed: "296 441 388",
  scale: 1,
  method: "text",
  is_comparative: true,
};

/** Flux SSE piloté par le test : chaque `send` pousse un événement. */
function controlledStream() {
  let controller!: ReadableStreamDefaultController<Uint8Array>;
  const body = new ReadableStream<Uint8Array>({ start: (c) => void (controller = c) });
  const encoder = new TextEncoder();
  return {
    body,
    send(event: string, data: unknown) {
      controller.enqueue(encoder.encode(`event: ${event}\ndata: ${JSON.stringify(data)}\n\n`));
    },
    close: () => controller.close(),
  };
}

let stream: ReturnType<typeof controlledStream>;
let askBodies: unknown[];

beforeEach(() => {
  stream = controlledStream();
  askBodies = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const json = (data: unknown) => new Response(JSON.stringify(data), { headers: { "Content-Type": "application/json" } });
      if (url.endsWith("/companies")) return json(COMPANIES);
      if (url.endsWith("/metrics")) return json(METRICS);
      if (url.endsWith("/health")) return json({ status: "ok" });
      if (url.endsWith("/ask/stream")) {
        askBodies.push(JSON.parse(String(init?.body)));
        return new Response(stream.body, { headers: { "Content-Type": "text/event-stream" } });
      }
      return new Response(JSON.stringify({ detail: "introuvable" }), { status: 404 });
    }),
  );
});

afterEach(() => vi.unstubAllGlobals());

function renderApp() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const router = createMemoryRouter(routes, { initialEntries: ["/"] });
  render(
    <AppProviders client={client}>
      <RouterProvider router={router} />
    </AppProviders>,
  );
}

async function askQuestion(text: string) {
  const user = userEvent.setup();
  await user.type(screen.getByLabelText("Votre question"), text);
  await user.keyboard("{Enter}");
  return user;
}

describe("Assistant", () => {
  it("shows tool steps live, then the answer with clickable citations and a source panel", async () => {
    renderApp();
    const user = await askQuestion("Quel est le résultat net d'ALPHA en 2024 ?");
    expect(askBodies[0]).toEqual({ question: "Quel est le résultat net d'ALPHA en 2024 ?", history: [] });

    stream.send("tool", { name: "get_figure", arguments: { company: "ALPHA", item: "resultat_net", year: 2024 } });
    expect(await screen.findByText("Recherche du résultat net d'ALPHA (2024)…")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Arrêter la réponse" })).toBeInTheDocument();

    const answer: AskAnswer = {
      answer: "Le résultat net de **ALPHA** pour 2024 est de **296 441 388 DT** [1].",
      refused: false,
      citations: [CITATION],
      ungrounded: [],
    };
    stream.send("answer", answer);
    stream.close();

    const chip = await screen.findByRole("button", { name: /^Source 1 : alpha-etats-financiers-consolides-2024\.pdf, page 2$/ });
    expect(screen.getByText("296 441 388 DT").tagName).toBe("STRONG");
    expect(screen.getByText("1 étape de recherche")).toBeInTheDocument();

    await user.click(chip);
    const panel = await screen.findByRole("dialog", { name: "Source [1]" });
    expect(within(panel).getByText("alpha-etats-financiers-consolides-2024.pdf")).toBeInTheDocument();
    expect(within(panel).getByText("296 441 388")).toBeInTheDocument();
    expect(within(panel).getByText("en dinars")).toBeInTheDocument();
    expect(within(panel).getByText("Texte du PDF")).toBeInTheDocument();
    expect(within(panel).getByText("Consolidée")).toBeInTheDocument();
    expect(within(panel).getByText("Comparatif")).toBeInTheDocument();
    expect(within(panel).getByRole("link", { name: /Ouvrir le PDF à la page 2/ })).toHaveAttribute(
      "href",
      "https://www.bvmt.com.tn/alpha-2024.pdf#page=2",
    );

    await user.keyboard("{Escape}");
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("shows a refusal in a neutral notice with factual alternatives", async () => {
    renderApp();
    const user = await askQuestion("Dois-je acheter des actions ALPHA ?");
    stream.send("answer", {
      answer: "Je ne donne pas de conseil d'achat, de vente ou de placement.",
      refused: true,
      citations: [],
      ungrounded: [],
    });
    stream.close();

    expect(await screen.findByText("Pas de conseil d'investissement")).toBeInTheDocument();
    const alternative = screen.getByRole("button", { name: "Quelle est la rentabilité des capitaux propres d'ALPHA en 2024 ?" });

    stream = controlledStream();
    await user.click(alternative);
    expect(askBodies[1]).toMatchObject({ question: "Quelle est la rentabilité des capitaux propres d'ALPHA en 2024 ?" });
  });

  it("replaces the agent's ungrounded note by a discreet warning", async () => {
    renderApp();
    await askQuestion("Revenus d'ALPHA ?");
    stream.send("answer", {
      answer:
        "Les revenus atteignent 12 DT.\n\nAttention : certains nombres de cette réponse ne figurent pas dans les données consultées (12). Vérifiez-les dans les documents sources.",
      refused: false,
      citations: [],
      ungrounded: ["12"],
    });
    stream.close();

    expect(await screen.findByText(/Ce nombre ne figure pas dans les données consultées/)).toBeInTheDocument();
    expect(screen.queryByText(/Attention : certains nombres/)).not.toBeInTheDocument();
  });

  it("shows the server error and lets the user ask again", async () => {
    renderApp();
    await askQuestion("Résultat d'ALPHA ?");
    stream.send("error", { detail: "Clé GROQ_API_KEY manquante" });
    stream.close();
    expect(await screen.findByText("Clé GROQ_API_KEY manquante")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Reposer la question/ })).toBeInTheDocument();
  });
});
