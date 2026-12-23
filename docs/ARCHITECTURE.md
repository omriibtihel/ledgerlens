# Architecture de LedgerLens

LedgerLens suit une architecture hexagonale (ports et adaptateurs) en cinq couches. La règle de dépendance est simple : une couche ne dépend que des couches plus internes. Le domaine ne connaît ni la base de données, ni HTTP, ni le modèle de langage.

```mermaid
flowchart TB
    subgraph interfaces["interfaces : API FastAPI, ligne de commande"]
    end
    subgraph application["application : cas d'usage"]
        ING[IngestionService]
        FIN[FinanceService]
        DOC[DocumentSearchService]
        AG[Agent + FinanceToolkit]
        EV[Évaluation]
        PORTS{{ports : UnitOfWork, SearchIndex, ChatClient}}
    end
    subgraph domain["domain : règles métier pures"]
        TAX[taxonomie des postes]
        RAT[ratios]
        GUA[garde-fous]
    end
    subgraph extraction["extraction : PDF vers chiffres"]
    end
    subgraph infrastructure["infrastructure : adaptateurs"]
        SQL[(SQLAlchemy : SQLite / PostgreSQL)]
        BM25[recherche BM25]
        LLM[client Groq compatible OpenAI]
    end
    interfaces --> application
    application --> domain
    application --> extraction
    extraction --> domain
    infrastructure -. implémente .-> PORTS
    BOOT[bootstrap.py : racine de composition] --> interfaces
    BOOT --> infrastructure
```

## Les couches

| Couche | Dossier | Rôle | Dépend de |
| --- | --- | --- | --- |
| Domaine | `ledgerlens/domain` | Objets métier, taxonomie des postes, formules des ratios, garde-fous | rien (sauf `shared`) |
| Extraction | `ledgerlens/extraction` | Lire un PDF (texte ou OCR) et en sortir des chiffres normalisés | domaine |
| Application | `ledgerlens/application` | Cas d'usage : ingérer, interroger, chercher, répondre, évaluer | domaine, extraction, ports |
| Infrastructure | `ledgerlens/infrastructure` | Implémentations concrètes des ports : base SQL, BM25, client LLM | ports, domaine |
| Interfaces | `ledgerlens/interfaces` | API HTTP et ligne de commande, couches minces | application |

`bootstrap.py` est le seul fichier qui connaît toutes les implémentations : il les assemble et les injecte. `config.py` est le seul qui lit l'environnement.

## Patrons de conception utilisés

| Patron | Où | Pourquoi |
| --- | --- | --- |
| Ports et adaptateurs | `application/ports.py`, `infrastructure/` | Remplacer SQLite par PostgreSQL, ou BM25 par une recherche vectorielle, sans toucher à la logique métier |
| Repository | `infrastructure/repositories.py` | Les services manipulent des objets du domaine, jamais des lignes SQL |
| Unit of Work | `SqlUnitOfWork` | Une ingestion (document, chiffres, passages) réussit ou échoue en bloc |
| Strategy | `extraction/readers.py` | Couche texte ou OCR : la suite de la chaîne ne fait pas la différence |
| Pipeline | `extraction/pipeline.py` | Chaque étape de l'extraction est un module testable seul |
| Registry | `application/agent/tools.py` (`@tool`) | Un outil se déclare une fois, avec son schéma JSON ; ajouter un outil = une méthode |
| Injection de dépendances | `bootstrap.py` | Les tests injectent une base en mémoire et un client LLM scénarisé |
| Objets valeur immuables | `domain/models.py` | Un chiffre et sa source ne changent pas après lecture |

## Parcours d'une question

```mermaid
sequenceDiagram
    participant U as Utilisateur
    participant API as API /ask
    participant G as Garde-fous
    participant A as Agent
    participant M as LLM (Groq)
    participant T as FinanceToolkit
    participant S as FinanceService
    U->>API: « Marge nette de la SFBT en 2024 ? »
    API->>G: demande de conseil d'investissement ?
    G-->>API: non
    API->>A: ask()
    A->>M: question + schémas des outils
    M-->>A: appel compute_ratio(SFBT, 2024, marge_nette)
    A->>T: dispatch
    T->>S: ratio()
    S-->>T: valeur, formule, chiffres et sources
    T-->>A: JSON avec ref [1], [2]
    A->>M: résultat de l'outil
    M-->>A: « La marge nette est de 20,3 % [1][2] »
    A->>G: conseil dans la réponse ? nombres non sourcés ?
    A-->>API: réponse, citations, contrôles
    API-->>U: réponse et liens vers les pages sources
```

## Parcours d'un document

1. `scripts/download.py fetch` télécharge les PDF listés dans `data/documents.csv`. Si le pare-feu du site rejette les requêtes automatiques, le script ne le contourne pas : `open` les ouvre dans le navigateur, `import` range les fichiers enregistrés et `check` vérifie qu'il ne manque rien.
2. `IngestionService.ingest_file` appelle `StatementExtractor.extract` :
   - `PdfLoader` lit chaque page avec la couche texte, ou par OCR si la page est un scan ;
   - `layout` regroupe les mots en lignes et repère l'en-tête des exercices (« 31.12.2024 », « déc.-24 ») ; chaque montant est rangé dans la colonne la plus proche ;
   - `statements` reconnaît le bilan et l'état de résultat ; `units` lit l'unité (dinars, milliers) ;
   - `domain.taxonomy` associe chaque intitulé à un poste normalisé, par correspondance exacte ;
   - `checks` vérifie que le bilan s'équilibre et baisse la confiance sinon.
3. Le document, ses chiffres et le texte de ses pages sont enregistrés dans une seule transaction. Réingérer un document le remplace.

## Stratégie de test

- Tests unitaires (`tests/unit`) : montants, unités, colonnes, taxonomie, ratios, garde-fous, lecture de la note BVMT.
- Tests d'intégration (`tests/integration`) : extraction sur des PDF générés (société, banque, scan lu par OCR), services sur une base SQLite en mémoire, agent avec un client LLM scénarisé, API avec le client de test FastAPI.
- Les doctests des modules sont exécutés avec les tests.
- Aucun test n'appelle le réseau ni un vrai modèle : la suite est rapide et reproductible.

## Étendre le projet

| Besoin | Où intervenir |
| --- | --- |
| Un nouveau poste comptable | Ajouter un `ItemDef` dans `domain/taxonomy.py` et un cas dans `tests/unit/test_layout_taxonomy.py` |
| Un nouveau ratio | Ajouter un `RatioDef` et son calcul dans `domain/ratios.py` |
| Un nouvel outil pour l'agent | Écrire une méthode décorée `@tool` dans `FinanceToolkit` |
| La recherche vectorielle | Écrire un adaptateur du port `SearchIndex` (bge-m3 + pgvector) et le brancher dans `bootstrap.py` |
| Un autre fournisseur de LLM | Écrire un adaptateur du port `ChatClient` |
| Les états des assurances | Ajouter les postes du format assurance à la taxonomie et retirer l'avertissement dans `pipeline.py` |
