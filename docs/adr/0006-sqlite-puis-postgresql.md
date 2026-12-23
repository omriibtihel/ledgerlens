# ADR 0006 : SQLite en développement, PostgreSQL en production

Statut : accepté (décembre 2026)

## Contexte

Le développement et les tests doivent démarrer sans installation. La mise en ligne et la recherche vectorielle demandent PostgreSQL avec pgvector.

## Décision

SQLAlchemy 2.0 avec une URL de base configurable. SQLite par défaut ; PostgreSQL (image `pgvector/pgvector`) dans `docker-compose.yml`. Les montants sont des entiers en dinars (`BigInteger`), jamais des flottants.

## Conséquences

- Aucune requête n'utilise de syntaxe propre à un seul moteur.
- Le schéma est créé au démarrage ; des migrations Alembic seront ajoutées avant la première évolution du schéma en production.
