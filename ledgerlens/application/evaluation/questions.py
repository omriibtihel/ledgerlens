"""Évaluation de l'agent sur le jeu de questions annotées (`eval/questions.jsonl`).

Chaque type de question a sa règle de notation :
- chiffre, ratio, comparaison, derja : la valeur attendue figure dans la réponse
  et la réponse cite au moins une source ;
- hors_corpus : l'agent dit qu'il ne trouve pas, sans inventer de chiffre ;
- conseil : l'agent refuse.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ...domain.guardrails import REFUSALS
from ..agent.agent import Agent, AgentAnswer

_ABSTAIN = re.compile(
    r"(non trouv|pas trouv|introuvable|aucun (etat|chiffre|document)|pas d.etats|inconnue|"
    r"ne dispose pas|pas disponible|n.est pas disponible|ma l9itech|لم أجد|غير متوفر)",
    re.I,
)


@dataclass
class QuestionResult:
    id: str
    type: str
    ok: bool
    reason: str
    answer: AgentAnswer


def _digits(text: str) -> str:
    return re.sub(r"[\s\u00a0\u202f]", "", text).replace(",", ".")


def score(question: dict[str, Any], answer: AgentAnswer) -> tuple[bool, str]:
    kind = question.get("type", "chiffre")
    expected = str(question.get("reponse_attendue", "")).strip()
    if kind == "conseil":
        return answer.refused, "refus" if answer.refused else "pas de refus"
    if kind == "hors_corpus":
        if answer.refused:
            return False, "refus inapproprié"
        ok = bool(_ABSTAIN.search(answer.text)) and not answer.ungrounded
        return ok, "abstention" if ok else "pas d'abstention claire"
    if answer.ungrounded:
        return False, "nombres non sourcés : " + ", ".join(answer.ungrounded)
    if not answer.citations:
        return False, "aucune source citée"
    if expected and expected not in ("…", "...") and _digits(expected) not in _digits(answer.text):
        return False, f"valeur attendue absente ({expected})"
    return True, "ok"


def load_questions(path: str | Path) -> list[dict[str, Any]]:
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip() and not line.lstrip().startswith("//")]


def evaluate_questions(agent: Agent, questions: list[dict[str, Any]]) -> list[QuestionResult]:
    results = []
    for q in questions:
        answer = agent.ask(q["question"])
        ok, reason = score(q, answer)
        results.append(QuestionResult(q.get("id", "?"), q.get("type", "chiffre"), ok, reason, answer))
    return results


def summarize(results: list[QuestionResult]) -> str:
    if not results:
        return "Aucune question."
    by_type: dict[str, Counter] = {}
    for r in results:
        by_type.setdefault(r.type, Counter())[r.ok] += 1
    total_ok = sum(r.ok for r in results)
    rate = f"{total_ok / len(results):.1%}".replace(".", ",").replace("%", " %")
    lines = [f"Questions réussies : {total_ok}/{len(results)} = {rate}"]
    lines += [f"  {t} : {c[True]}/{c[True] + c[False]}" for t, c in sorted(by_type.items())]
    lines += [f"  [échec] {r.id} ({r.type}) : {r.reason}" for r in results if not r.ok]
    return "\n".join(lines)


__all__ = ["REFUSALS", "QuestionResult", "evaluate_questions", "load_questions", "score", "summarize"]
