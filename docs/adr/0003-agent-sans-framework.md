# ADR 0003 : un agent écrit à la main plutôt qu'un framework

Statut : accepté (décembre 2026)

## Contexte

LangChain, LlamaIndex ou LangGraph accélèrent le prototypage, mais ajoutent des couches d'abstraction qui rendent le déroulé moins lisible et les tests plus difficiles. Le besoin ici est une boucle d'appels d'outils avec des contrôles avant et après.

## Décision

L'agent est une boucle d'une cinquantaine de lignes (`application/agent/agent.py`) qui parle au modèle par le port `ChatClient`. Les outils sont déclarés dans un registre. Le client concret utilise l'API compatible OpenAI de Groq.

## Conséquences

- Chaque étape est visible, journalisée (`trace`) et testable avec un client scénarisé.
- Changer de fournisseur de modèle revient à écrire un adaptateur.
- Si le besoin grandit (plusieurs agents, mémoire longue), LangGraph pourra être adopté derrière la même interface.
