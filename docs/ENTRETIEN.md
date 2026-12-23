# Présenter LedgerLens en entretien

Ce guide sert à préparer la présentation du projet et les questions techniques les plus probables. Relisez chaque module cité avant l'entretien et relancez les tests : un recruteur peut demander de montrer une partie du code.

## Le projet en 30 secondes

« LedgerLens lit les états financiers des sociétés cotées à la Bourse de Tunis et répond aux questions sur leurs chiffres. Le point clé : aucun chiffre ne vient du modèle de langage. Les montants sont extraits des PDF, vérifiés et stockés avec leur page source ; les ratios sont calculés par du code ; le modèle choisit seulement les outils et rédige. J'ai mesuré l'exactitude de l'extraction contre les synthèses publiées par la Bourse. »

## Questions probables

**Pourquoi ne pas faire un RAG classique ?**
Parce qu'un modèle qui lit un tableau dans un passage peut confondre les colonnes N et N-1, et qu'il calcule mal. Les chiffres sont donc extraits une fois, en base, et servis par des outils. Le texte reste indexé pour les questions qualitatives. Voir `docs/adr/0001`.

**Comment savez-vous à quelle colonne appartient un nombre ?**
Par la position des mots. La ligne d'en-tête qui porte les dates (« 31.12.2024 ») définit les colonnes, et chaque morceau de montant va dans la colonne la plus proche (`extraction/layout.py`). Sans position, « 665 693 193 170 » est ambigu.

**Et les PDF scannés ?**
Tesseract renvoie aussi une boîte par mot. Les coordonnées sont ramenées en points PDF, donc la suite du traitement est identique (patron Stratégie, `extraction/readers.py`). Les chiffres lus par OCR sont marqués et leur confiance est plus basse.

**Comment vérifiez-vous l'extraction ?**
De deux façons : les contrôles comptables (le total des actifs doit égaler le total des capitaux propres et des passifs) et l'évaluation contre la note annuelle de la BVMT, avec une tolérance égale à l'arrondi de l'unité du document.

**Comment empêchez-vous l'agent d'inventer ?**
La consigne le demande, mais surtout le code le vérifie : chaque nombre de la réponse doit apparaître dans les résultats d'outils, sinon il est signalé (`domain/guardrails.py`, `ungrounded_numbers`).

**Et le conseil d'investissement ?**
Refusé avant tout appel au modèle par une détection en français, en arabe et en derja, puis contrôlé dans la réponse. C'est une contrainte réglementaire : ce conseil relève de professionnels agréés.

**Pourquoi pas LangChain ?**
La boucle d'appels d'outils tient en une cinquantaine de lignes ; écrite à la main, elle est lisible, journalisée et testable avec un client scénarisé. Voir `docs/adr/0003`.

**Expliquez votre architecture.**
Hexagonale : le domaine (postes, ratios, règles) ne dépend de rien ; les cas d'usage dépendent de ports ; SQLAlchemy, BM25 et Groq sont des adaptateurs branchés dans `bootstrap.py`. Passer de SQLite à PostgreSQL, ou de BM25 à pgvector, ne touche pas la logique métier.

**Qu'est-ce qu'une unité de travail ?**
Un objet qui ouvre une transaction et expose les dépôts qui la partagent. L'ingestion d'un document (document, chiffres, texte des pages) réussit ou échoue en bloc.

**Comment testez-vous sans réseau ?**
Les PDF de test sont générés (`tests/integration/pdf_factory.py`), y compris un scan ; la base est SQLite en mémoire ; le modèle est remplacé par un client qui rejoue des réponses préparées.

**Quelles limites connaissez-vous ?**
Les mises en page atypiques (tableaux sur deux pages, colonnes très serrées), les états des assurances (pas encore pris en charge), et la détection du conseil par motifs, qui peut se tromper. Chaque limite est mesurée par l'évaluation et documentée.

**Que feriez-vous ensuite ?**
La recherche vectorielle multilingue (bge-m3 et pgvector, fusion avec BM25), la mesure sur les vrais PDF de la BVMT, puis l'élargissement aux 75 sociétés cotées.

## Questions sur l'interface web

**Comment l'interface affiche-t-elle la réponse en direct ?**
`POST /ask/stream` renvoie un flux Server-Sent Events : un événement `tool` par outil appelé, puis `answer` ou `error`. EventSource ne sait faire que des GET, donc la réponse de `fetch` est lue avec un lecteur de flux. Le découpage des événements est isolé dans `frontend/src/lib/sse/parseSse.ts` et testé sans réseau : fins de ligne CRLF, caractère UTF-8 coupé entre deux paquets, arrêt en cours de route.

**Pourquoi un reducer pour la conversation ?**
Les transitions (question posée, étape d'outil, réponse, erreur, arrêt) sont des fonctions pures, testables sans React ni réseau (`conversation.ts`). Un événement qui arrive après un arrêt est ignoré par construction.

**Comment évitez-vous d'injecter du HTML venu du modèle ?**
La réponse est découpée en blocs et en éléments (gras, listes, renvois `[n]`) par `answerText.ts`, puis rendue en composants React. Aucun `dangerouslySetInnerHTML`.

**Comment la démo en ligne fonctionne-t-elle sans back-end ?**
Un script enregistre les réponses de l'API réelle sur la base de démonstration (sociétés fictives). En mode démo, `fetch` est remplacé par une fonction qui rejoue ces réponses, y compris le flux SSE avec ses délais. Le reste du code (client, lecteur SSE, composants) est exactement celui de la version connectée ; seules les questions enregistrées ont une réponse, et un bandeau le dit.

**Comment l'interface suit-elle l'API ?**
`frontend/src/lib/api/types.ts` reprend `schemas.py` champ par champ. Une évolution de l'API se reporte dans ce fichier et TypeScript, en mode strict, signale chaque endroit à adapter.

## À maîtriser avant l'entretien

1. Lancer `pytest -q` et savoir dire ce que vérifie chaque fichier de test.
2. Lire `extraction/layout.py` et expliquer `find_columns` et `parse_row` sur un exemple.
3. Lire `application/agent/agent.py` et décrire la boucle et les trois garde-fous.
4. Dans le front : lire `parseSse.ts`, `askStream.ts` et `conversation.ts`, et savoir expliquer le trajet d'un événement SSE jusqu'à l'écran.
5. Ajouter un ratio vous-même (par exemple la marge d'exploitation) en suivant `docs/ARCHITECTURE.md` : c'est le meilleur moyen de prouver que vous maîtrisez le code.
