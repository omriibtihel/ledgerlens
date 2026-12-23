# ADR 0005 : architecture hexagonale et unité de travail

Statut : accepté (décembre 2026)

## Contexte

Le projet combine des technologies qui évolueront : base SQLite puis PostgreSQL, recherche BM25 puis vectorielle, un fournisseur de LLM qui peut changer. La logique métier (postes, ratios, règles) doit rester stable et testable.

## Décision

Les services de la couche application dépendent de ports (protocoles Python) : `UnitOfWork` et ses dépôts, `SearchIndex`, `ChatClient`. Les adaptateurs concrets vivent dans `infrastructure`. `bootstrap.py` les assemble. Une unité de travail regroupe les dépôts d'une même transaction.

## Conséquences

- Chaque changement de technologie se limite à un adaptateur et à une ligne de `bootstrap.py`.
- Les tests d'intégration tournent sur SQLite en mémoire en quelques secondes.
- Un peu plus de code qu'une application monolithique ; c'est le prix d'une base maintenable.
