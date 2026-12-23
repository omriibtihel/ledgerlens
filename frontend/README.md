# LedgerLens — interface web

Interface de l'assistant LedgerLens : on interroge les états financiers des sociétés cotées à la Bourse de Tunis, et chaque chiffre de la réponse renvoie à la page du PDF d'où il est tiré.

React 19, TypeScript strict, Vite, Tailwind CSS 4, TanStack Query, React Router, Recharts. Tests avec Vitest et Testing Library.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../docs/screenshots/assistant-accueil-dark.png">
  <img alt="Écran d'accueil de l'assistant" src="../docs/screenshots/assistant-accueil.png">
</picture>

## Lancer

Node.js 22.22 ou plus (24 recommandé), requis par Vitest, jsdom et React Router. L'API doit tourner sur `http://127.0.0.1:8000` (voir le README à la racine) :

```powershell
python scripts/seed_demo.py
$env:LEDGERLENS_DATABASE_URL="sqlite:///data/demo.db"
python -m ledgerlens serve
```

Puis, dans `frontend/` :

```powershell
npm install
npm run dev          # http://localhost:5173
```

Pour une autre adresse d'API, copier `.env.example` en `.env.local` et changer `VITE_API_URL`.

L'API n'autorise que l'origine `http://localhost:5173` (CORS, `LEDGERLENS_CORS_ORIGINS`). Vite est donc réglé sur `localhost` et ce port exact (`strictPort`) : ouvrir `http://127.0.0.1:5173` ferait échouer les appels.

| Commande | Rôle |
| --- | --- |
| `npm run dev` | serveur de développement |
| `npm test` | tests (sans réseau) |
| `npm run lint` | ESLint |
| `npm run typecheck` | TypeScript, mode strict (code et scripts) |
| `npm run build` | build de production dans `dist/` |
| `npm run build:demo` | build de la démo hors ligne |
| `npm run record-demo` | enregistre les réponses de l'API pour la démo |
| `npm run screenshots` | captures d'écran dans `docs/screenshots/` (Edge ou Chrome installé) |

## Écrans

- **Assistant** (`/`) : conversation avec l'agent. Les outils appelés s'affichent en direct, en phrases (« Recherche du résultat net d'ALPHA (2024)… »). Chaque renvoi `[n]` devient une pastille qui ouvre le panneau Source : document, page, valeur imprimée, échelle, méthode texte ou OCR, base, mention « comparatif », lien vers le PDF à la bonne page (`url#page=N`). Un refus de conseil d'investissement s'affiche dans un encadré neutre, avec des questions factuelles à poser à la place. Les nombres sans source (`ungrounded`) donnent un avertissement discret. La conversation est conservée dans le navigateur, et chaque réponse se copie avec ses sources.
- **Sociétés** (`/societes`, `/societes/:code`) : chiffres clés N et N-1, graphique, ratios avec leur formule et leurs données, tableau de tous les postes publiés. Chaque valeur a son bouton Source.
- **Comparer** (`/comparer`) : un poste ou un ratio, jusqu'à 5 sociétés. Les réglages sont dans l'URL, qu'on peut donc partager.
- **Documents** (`/recherche`) : recherche plein texte dans les états et les notes.
- **Méthode** (`/methode`) : la démarche, tirée des décisions d'architecture du dépôt (`docs/adr`). Elle couvre le parcours d'un chiffre, la lecture par position, les garde-fous, le choix contre un RAG classique, l'architecture et les limites.

Thème clair, sombre ou celui du système, mémorisé et appliqué avant le premier affichage.

## Démo en ligne

En ligne : **https://omriibtihel.github.io/ledgerlens/**

`npm run build:demo` produit une version qui tourne **sans back-end** : `fetch` y est remplacé par une fonction qui rejoue des réponses enregistrées depuis l'API réelle (`src/demo/`). Le flux SSE est rejoué avec ses délais d'origine. Le reste du code (client, lecteur SSE, composants) est celui de la version connectée. Un bandeau signale le mode démo, et une question non enregistrée reçoit une réponse qui explique la limite.

- **Enregistrer** : lancer l'API sur la base de démonstration (sociétés fictives ALPHA et BEX), puis `npm run record-demo`. Le script refuse une autre base, sauf avec `--force`, pour que la démo publique ne montre que des données fictives. `npm run record-demo -- --only "Question ?"` réenregistre une seule question. Les réponses sont de vraies sorties du modèle : relisez-les avant de publier.
- **Publier** : le workflow [`.github/workflows/demo.yml`](../.github/workflows/demo.yml) construit la démo et la publie sur GitHub Pages à chaque push sur `main`. Il faut l'activer une fois dans *Settings > Pages > Source : GitHub Actions*. Le site est servi sous `/<dépôt>/` (variable `VITE_BASE`), et `404.html` sert de repli pour les routes.
- **Essayer en local** : `npm run build:demo`, puis `npx vite preview --mode demo --port 4174`.

Le code de démo et ses données (≈ 290 Ko, 14 Ko compressés) ne sont chargés que dans ce mode : le build normal n'en contient rien.

## Architecture

```
src/
├── app/                 routes, fournisseurs (TanStack Query, panneau Source, conversation), mise en page
├── config.ts            VITE_API_URL, VITE_DEMO
├── lib/
│   ├── api/             types (copie de schemas.py), client fetch + ApiError, routes, requêtes TanStack
│   ├── sse/parseSse.ts  lecteur Server-Sent Events, pur et testé
│   ├── ask/askStream.ts POST /ask/stream → événements typés tool / answer / error
│   ├── theme.ts         thème clair / sombre / système
│   └── format.ts        montants, pourcentages, libellés de source
├── components/
│   ├── ui/              composants de base (Button, Card, Drawer, icônes...)
│   ├── source/          panneau Source partagé par tous les écrans
│   └── charts/          couleurs tirées des jetons du thème, graduations « rondes »
├── demo/                démo hors ligne : format des enregistrements, rejeu de fetch
└── features/
    ├── assistant/       conversation (reducer pur + hook + sauvegarde), découpage de la réponse, libellés d'outils
    ├── companies/
    ├── compare/
    ├── search/
    └── method/
scripts/
├── record-demo.ts       enregistre les réponses de l'API pour la démo
└── screenshots.mjs      captures d'écran avec le navigateur installé
```

Principes :

- **Contrats explicites.** `lib/api/types.ts` reprend `schemas.py` champ par champ, et la forme d'une citation suit `Citation.to_dict` (tools.py). Une évolution de l'API se reporte dans ce fichier, puis `tsc` signale chaque endroit à adapter.
- **Le flux SSE est isolé.** EventSource ne gère pas le POST : `askStream` lit le corps de la réponse `fetch` avec un lecteur de flux, et `parseSse` découpe les événements selon le standard (CRLF, morceaux coupés au milieu d'un caractère UTF-8, commentaires). Ces modules n'ont aucune dépendance à React et sont testés sans réseau, y compris sur le rejeu de la démo.
- **Logique pure, composants minces.** L'état de la conversation est un reducer (`conversation.ts`). La réponse est découpée en blocs par `answerText.ts`, les étapes d'outils sont traduites par `toolLabels.ts`, et les graduations des axes viennent de `niceScale.ts`. Ces modules sont testés seuls.
- **Aucun HTML injecté.** Le Markdown léger du modèle (gras, listes) est découpé puis rendu en éléments React, sans `dangerouslySetInnerHTML`. Les renvois `[1]` et `【1】` sont reconnus.
- **Thème par jetons.** Les couleurs sont des variables CSS (`index.css`), redéfinies pour le thème sombre. Les graphiques lisent les mêmes jetons.
- **Accessibilité.** Le panneau Source est un dialogue modal : il garde le focus, se ferme avec Échap et rend le focus à l'élément qui l'a ouvert. Les étapes en cours sont annoncées (`aria-live`), les animations respectent `prefers-reduced-motion`, et le contraste vise le niveau AA.

## Limites connues

- L'API envoie la réponse de l'agent d'un seul bloc, à la fin : ce qui s'affiche en direct, ce sont les étapes d'outils. L'interface déroule ensuite la réponse en moins de 1,2 s. Afficher le texte mot à mot demanderait un flux de jetons côté API.
- La fiche société fait une requête par poste et par exercice (environ 45), faute de route groupée dans l'API. Les résultats sont mis en cache ; les postes non publiés apparaissent en 404 dans la console du navigateur.
- Les PDF de la base de démonstration ont une URL `demo://`, sans version en ligne : le panneau Source n'affiche alors pas de lien.
- La démo en ligne ne répond qu'aux questions enregistrées.
