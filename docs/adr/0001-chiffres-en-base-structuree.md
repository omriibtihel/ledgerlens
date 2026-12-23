# ADR 0001 : les chiffres vivent dans une base structurée, pas dans le texte du RAG

Statut : accepté (décembre 2026)

## Contexte

Un RAG classique découpe les documents en passages et laisse le modèle de langage lire les chiffres dans ces passages. Pour des états financiers, cela pose deux problèmes : le modèle peut mal lire une colonne ou recopier un montant de l'exercice précédent, et il ne peut pas calculer de ratio de façon fiable.

## Décision

Les chiffres sont extraits une fois, à l'ingestion, vers une table `figures` (poste normalisé, exercice, montant en dinars, page, intitulé d'origine, méthode de lecture, confiance). L'agent les obtient par des outils (`get_figure`, `compute_ratio`, `compare`). Le texte des pages reste indexé pour les questions qualitatives (« pourquoi le résultat a baissé »).

## Conséquences

- Une question sur un chiffre reçoit une valeur exacte et sa page, vérifiable.
- L'extraction devient le point critique : elle est évaluée contre les synthèses publiées par la BVMT.
- Ajouter un poste demande de compléter la taxonomie, ce qui est explicite et testé.
