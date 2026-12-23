# LedgerLens

[![CI](https://github.com/omriibtihel/ledgerlens/actions/workflows/ci.yml/badge.svg)](https://github.com/omriibtihel/ledgerlens/actions/workflows/ci.yml)
[![Démo en ligne](https://github.com/omriibtihel/ledgerlens/actions/workflows/demo.yml/badge.svg)](https://omriibtihel.github.io/ledgerlens/)
![Python](https://img.shields.io/badge/Python-FastAPI-3776AB?logo=python&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-React-3178C6?logo=typescript&logoColor=white)
[![Licence MIT](https://img.shields.io/badge/licence-MIT-informational)](LICENSE)

**[▶ Essayer la démo en ligne](https://omriibtihel.github.io/ledgerlens/)** : sociétés fictives, réponses enregistrées depuis l'API réelle, sans installation.

Assistant IA qui lit les états financiers publiés par les sociétés cotées à la Bourse de Tunis (BVMT) et répond aux questions sur leurs chiffres, en français, en arabe ou en derja. Chaque chiffre renvoie à la page du document dont il vient, et chaque ratio est calculé par du code, pas par le modèle de langage.

> LedgerLens décrit des chiffres publiés. Il ne donne aucun conseil d'investissement.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/assistant-reponse-dark.png">
  <img alt="L'assistant répond avec des renvois [1] et [2] vers les pages des états financiers" src="docs/screenshots/assistant-reponse.png">
</picture>

| Panneau Source | Fiche société | Comparaison |
| --- | --- | --- |
| ![Panneau Source : document, page, valeur imprimée, échelle, méthode, base](docs/screenshots/assistant-source.png) | ![Fiche société : chiffres clés N et N-1, graphique, ratios](docs/screenshots/societe-alpha.png) | ![Comparaison d'un ratio entre sociétés](docs/screenshots/comparer.png) |

**Démo en ligne** : [omriibtihel.github.io/ledgerlens](https://omriibtihel.github.io/ledgerlens/). L'interface y tourne sans back-end, sur des réponses enregistrées depuis l'API réelle (sociétés fictives) ; seules les questions proposées ont une réponse. Elle est publiée sur GitHub Pages à chaque push par [.github/workflows/demo.yml](.github/workflows/demo.yml) ; voir [frontend/README.md](frontend/README.md#démo-en-ligne). La page [Méthode](https://omriibtihel.github.io/ledgerlens/methode) explique la démarche en cinq minutes.

## Ce que fait le projet

- **Extraction des états financiers** : lecture des PDF publiés (texte ou scannés, par OCR), reconstruction des colonnes d'exercice à partir de la position des mots, reconnaissance des postes du bilan et de l'état de résultat, au format des sociétés commerciales comme des banques.
- **Contrôles comptables** : un bilan qui ne s'équilibre pas est signalé et ses chiffres perdent en confiance.
- **Chiffres sourcés** : chaque valeur garde son document, sa page, son intitulé d'origine, son unité et sa méthode de lecture.
- **Ratios par code** : marge nette, rentabilité des capitaux propres, endettement, croissances, coefficient d'exploitation bancaire ; la formule et les données sont renvoyées avec le résultat.
- **Agent à outils** : le modèle choisit les outils (chiffre, ratio, comparaison, recherche dans les notes) ; des garde-fous écrits en code refusent les demandes de conseil d'investissement et signalent tout nombre absent des données.
- **Interface web** : conversation en direct (étapes de l'agent, pastilles de renvoi, panneau Source avec lien vers la page du PDF), fiches société, comparaisons, recherche dans les notes, page « Méthode ». React et TypeScript strict, thème clair ou sombre.
- **Évaluation chiffrée** : l'extraction est comparée aux synthèses publiées par la BVMT ; l'agent est noté sur un jeu de questions annotées.

## Démarrage rapide

```bash
python -m venv .venv && source .venv/bin/activate      # Windows : .venv\Scripts\activate
pip install -e ".[dev]"
# OCR : installer Tesseract (avec le français) et Poppler
#   Ubuntu : sudo apt install tesseract-ocr tesseract-ocr-fra poppler-utils
#   Windows : installeurs Tesseract (UB Mannheim) et Poppler, puis ajouter leurs dossiers au PATH
cp .env.example .env                                    # puis renseigner GROQ_API_KEY

pytest -q                                               # plus de 100 tests, sans réseau ni clé API
```

### Avec les vrais documents de la BVMT

```bash
python scripts/download.py fetch                         # télécharge les PDF de data/documents.csv dans data/raw/
# Si le pare-feu du site rejette les requêtes automatiques (« Request Rejected ») :
python scripts/download.py open                          # ouvre chaque PDF manquant dans le navigateur
python scripts/download.py import                        # les copie depuis Téléchargements (ou --from DOSSIER)
python scripts/download.py check                         # présent / absent / invalide ; code 1 s'il en manque
ledgerlens companies data/societes.csv
ledgerlens extract data/raw/SFBT/sfbt-etats-financiers-annuels-consolides-31-12-2024.pdf   # aperçu, sans enregistrer
ledgerlens ingest-manifest data/documents.csv
ledgerlens show SFBT --year 2024
ledgerlens ratio SFBT marge_nette --year 2024

# Évaluer l'extraction contre la note BVMT « Évolution des résultats annuels des sociétés cotées »
ledgerlens reference rapport-final-2025.pdf --year 2025 --out eval/reference.csv
ledgerlens eval-extraction eval/reference.csv

# Interroger l'agent (clé Groq requise)
ledgerlens ask "Quelle est la marge nette de la SFBT en 2024 ?"
ledgerlens eval-questions eval/questions.jsonl

# API et documentation interactive sur http://localhost:8000/docs
ledgerlens serve
```

### Interface web

```powershell
python scripts/seed_demo.py                              # base de démonstration (ALPHA, BEX)
$env:LEDGERLENS_DATABASE_URL="sqlite:///data/demo.db"
python -m ledgerlens serve                               # API sur http://127.0.0.1:8000
cd frontend; npm install; npm run dev                    # interface sur http://localhost:5173
```

Détails dans [frontend/README.md](frontend/README.md).

### Avec Docker (API + PostgreSQL/pgvector)

```bash
docker compose up --build
```

## API

| Méthode | Route | Rôle |
| --- | --- | --- |
| GET | `/companies` | Sociétés et exercices disponibles |
| GET | `/metrics` | Postes et ratios disponibles |
| GET | `/companies/{code}/figures/{poste}?year=2024` | Un chiffre et sa source |
| GET | `/companies/{code}/ratios/{ratio}?year=2024` | Un ratio, sa formule et ses données |
| GET | `/compare?companies=BT,BTE&year=2024&metric=rentabilite_capitaux_propres` | Comparaison de 2 à 5 sociétés |
| GET | `/search?q=...` | Recherche dans les notes |
| POST | `/ask` | Question en langage naturel |
| POST | `/ask/stream` | Même chose, en flux SSE (outils appelés, puis réponse) |

## Architecture

Architecture hexagonale en cinq couches (domaine, extraction, application, infrastructure, interfaces), avec les patrons Repository, Unit of Work, Strategy, Registry et une racine de composition. Détails, schémas et guide d'extension : [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). Les choix structurants sont justifiés dans [docs/adr](docs/adr).

```
ledgerlens/
├── domain/           modèles, taxonomie des postes, ratios, garde-fous (aucune dépendance technique)
├── extraction/       PDF -> chiffres : lecture texte/OCR, colonnes, unités, contrôles
├── application/      cas d'usage : ingestion, finance, recherche, agent, évaluation ; ports
├── infrastructure/   adaptateurs : SQLAlchemy, BM25, client Groq
├── interfaces/       API FastAPI, ligne de commande
├── bootstrap.py      assemblage des dépendances
└── config.py         configuration depuis l'environnement
tests/                unitaires et intégration (PDF générés, base en mémoire, LLM scénarisé)
scripts/download.py   téléchargement des PDF de la BVMT
scripts/diagnose_download.py   ce que renvoie le site pour la première URL (corps dans data/raw/_debug/)
docs/                 architecture et décisions d'architecture (ADR)
frontend/             interface web : React, TypeScript, Vite, Tailwind, TanStack Query
```

## État du projet

| Étape | Contenu | État |
| --- | --- | --- |
| 1 | Extraction texte et OCR, contrôles, base, ratios, agent, API, évaluation | fait, testé sur des PDF générés |
| 1 bis | Mesure de l'exactitude sur les vrais PDF de la BVMT (Tunindex20, 2023 à 2025) | à faire |
| 2 | Recherche vectorielle multilingue (bge-m3, pgvector) et fusion RRF avec BM25 | à faire |
| 3 | Jeu de 60 questions annotées, mesures en derja, évaluation RAGAS | à faire |
| 4 | Interface React/TypeScript et démo en ligne (GitHub Pages, réponses enregistrées) | fait |

## Sources des données

Les états financiers sont publiés par les sociétés cotées au titre de leur obligation d'information et mis en ligne par la [BVMT](https://www.bvmt.com.tn). LedgerLens ne republie pas ces documents : il en cite de courts extraits et renvoie au lien d'origine. Les PDF restent hors du dépôt (`data/raw/` est ignoré par Git).

## Licence

MIT, voir [LICENSE](LICENSE).
