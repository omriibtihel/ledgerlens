# ADR 0002 : l'extraction s'appuie sur la position des mots

Statut : accepté (décembre 2026)

## Contexte

Dans le texte brut d'un état financier, « 665 693 193 170 » peut se lire comme un seul nombre ou comme 665 693 et 193 170. Les références de note (« 3.19 », « A1 », « 15 ») se mêlent aux montants. Certains PDF sont des scans.

## Décision

Chaque mot est lu avec sa boîte englobante, par pdfplumber pour la couche texte et par Tesseract pour les scans. La ligne d'en-tête qui porte les dates d'exercice définit les colonnes ; chaque morceau de montant est rangé dans la colonne la plus proche. Quand aucune position n'est disponible (note de synthèse de la BVMT), toutes les coupes possibles sont énumérées et un indice extérieur tranche (la variation imprimée).

## Conséquences

- La même logique sert aux PDF texte et aux scans.
- Les mises en page atypiques (colonnes très serrées, tableaux sur deux pages) sont le principal risque ; elles se détectent par l'évaluation et les contrôles comptables.
- Une structuration par LLM reste possible en dernier recours, à condition de vérifier que chaque valeur proposée figure bien dans le texte de la page.
