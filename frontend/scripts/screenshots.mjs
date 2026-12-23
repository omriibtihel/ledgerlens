/**
 * Captures d'écran de l'interface, pour le README et la vérification visuelle.
 *
 *   node scripts/screenshots.mjs [URL] [--out ../docs/screenshots] [--browser msedge|chrome] [--no-ask]
 *
 * Utilise le navigateur déjà installé (Edge ou Chrome) via playwright-core : aucun
 * téléchargement. L'interface doit tourner (npm run dev) ainsi que l'API, ou être
 * construite en mode démo (npm run build:demo && npm run preview:demo).
 */
import { mkdir } from "node:fs/promises";
import path from "node:path";
import { chromium } from "playwright-core";

const args = process.argv.slice(2);
const option = (name, fallback) => {
  const i = args.indexOf(name);
  return i === -1 ? fallback : args[i + 1];
};
const base = (args.find((a) => /^https?:\/\//.test(a)) ?? "http://localhost:5173").replace(/\/+$/, "");
const out = path.resolve(option("--out", "../docs/screenshots"));
const channel = option("--browser", "msedge");
const ask = !args.includes("--no-ask");

// Une question proposée par l'écran d'accueil : elle existe aussi dans la démo enregistrée.
const QUESTION = /^Quelle est la rentabilité des capitaux propres d'ALPHA|^Compare le total des actifs/;

async function shoot(page, name) {
  const file = path.join(out, `${name}.png`);
  await page.screenshot({ path: file });
  console.log(`  ${path.relative(process.cwd(), file)}`);
}

async function settle(page) {
  await page.waitForLoadState("networkidle");
  await page.waitForTimeout(400); // animations d'entrée
}

await mkdir(out, { recursive: true });
const browser = await chromium.launch({ channel });
try {
  for (const scheme of ["light", "dark"]) {
    const context = await browser.newContext({
      viewport: { width: 1440, height: 900 },
      deviceScaleFactor: 1,
      colorScheme: scheme,
      locale: "fr-FR",
    });
    const page = await context.newPage();
    page.on("pageerror", (e) => console.error(`  [${scheme}] erreur de page : ${e.message}`));
    page.on("console", (m) => m.type() === "error" && console.error(`  [${scheme}] console : ${m.text()}`));
    const suffix = scheme === "dark" ? "-dark" : "";

    await page.goto(`${base}/`);
    await settle(page);
    await shoot(page, `assistant-accueil${suffix}`);

    if (ask) {
      await page.getByRole("button", { name: QUESTION }).first().click();
      await page.getByText("Sources", { exact: true }).waitFor({ timeout: 90_000 });
      await page.waitForTimeout(1500);
      await shoot(page, `assistant-reponse${suffix}`);
      await page.getByRole("button", { name: /^Source 1 :/ }).first().click();
      await page.getByRole("dialog").waitFor();
      await page.waitForTimeout(400);
      await shoot(page, `assistant-source${suffix}`);
      await page.keyboard.press("Escape");
    }

    for (const [route, name] of [
      ["/societes", "societes"],
      ["/societes/ALPHA", "societe-alpha"],
      ["/comparer", "comparer"],
      ["/recherche?q=r%C3%A9sultat", "documents"],
      ["/methode", "methode"],
    ]) {
      await page.goto(`${base}${route}`);
      await settle(page);
      await shoot(page, `${name}${suffix}`);
    }

    // Mise en page mobile, en clair seulement
    if (scheme === "light") {
      await page.setViewportSize({ width: 390, height: 844 });
      await page.goto(`${base}/`);
      await settle(page);
      await shoot(page, "mobile-assistant");
      await page.goto(`${base}/societes/ALPHA`);
      await settle(page);
      await shoot(page, "mobile-societe");
    }
    await context.close();
  }
} finally {
  await browser.close();
}
