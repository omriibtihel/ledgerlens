# ADR 0004 : les garde-fous critiques sont appliqués par du code

Statut : accepté (décembre 2026)

## Contexte

Une consigne donnée au modèle (« ne donne pas de conseil d'investissement », « ne cite que des chiffres des outils ») est généralement suivie, mais pas toujours. Or un conseil d'investissement relève de professionnels agréés, et un chiffre inventé ruine la confiance.

## Décision

Trois contrôles en code entourent le modèle :
1. avant l'appel : une demande de conseil (français, arabe, derja) reçoit un refus sans appel au modèle ;
2. après l'appel : une réponse qui recommande d'acheter ou de vendre est remplacée par le refus ;
3. après l'appel : les nombres de la réponse absents des résultats d'outils sont signalés à l'utilisateur et comptés dans l'évaluation.

## Conséquences

- Les règles sont testables sans modèle.
- La détection par motifs peut produire des faux positifs ou négatifs ; le jeu de questions en mesure le taux, et les motifs s'enrichissent au fil des cas rencontrés.
