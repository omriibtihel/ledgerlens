"""L'agent : une boucle d'appels d'outils, encadrée par des garde-fous écrits en code.

Déroulé d'une question :
1. garde-fou d'entrée : une demande de conseil d'investissement reçoit un refus,
   sans appel au modèle ;
2. boucle : le modèle choisit des outils, le code les exécute, renvoie les
   résultats, jusqu'à une réponse finale ou la limite d'étapes ;
3. garde-fous de sortie : une réponse qui recommande d'acheter ou de vendre est
   remplacée par le refus ; les nombres absents des résultats d'outils sont
   signalés (`ungrounded`), pour la réponse comme pour l'évaluation.

L'agent est écrit à la main, sans framework : chaque étape est visible et
testable (voir docs/adr/0003-agent-sans-framework.md).
"""

from __future__ import annotations

import json
import re
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from ...domain.guardrails import answer_gives_advice, is_investment_advice_request, refusal, ungrounded_numbers
from ..ports import ChatClient
from .prompts import SYSTEM_PROMPT
from .tools import FinanceToolkit

UNGROUNDED_NOTE = (
    "\n\nAttention : certains nombres de cette réponse ne figurent pas dans les données consultées ({nums}). "
    "Vérifiez-les dans les documents sources."
)
STEP_LIMIT_ANSWER = "Je n'ai pas pu terminer la recherche dans le nombre d'étapes prévu. Reformulez la question, par exemple avec la société et l'exercice."
_REF = re.compile(r"\[(\d{1,3})\]")
# Certains modèles (gpt-oss) écrivent leurs renvois entre crochets lenticulaires : 【1】.
_FULLWIDTH_REF = re.compile(r"【\s*(\d{1,3})\s*】")


def _normalize_refs(text: str) -> str:
    """Ramène les renvois à la forme [n], celle que lisent les contrôles et l'interface.

    >>> _normalize_refs("296 441 388 DT【1】 et 20,3 %【 2 】.")
    '296 441 388 DT[1] et 20,3 %[2].'
    """
    return _FULLWIDTH_REF.sub(r"[\1]", text)


@dataclass
class ToolTrace:
    name: str
    arguments: dict[str, Any]
    result: dict[str, Any]
    duration_ms: int


@dataclass
class AgentAnswer:
    question: str
    text: str
    citations: list[dict[str, Any]] = field(default_factory=list)
    refused: bool = False
    ungrounded: list[str] = field(default_factory=list)
    trace: list[ToolTrace] = field(default_factory=list)
    steps: int = 0


class Agent:
    def __init__(self, client: ChatClient, toolkit_factory: Callable[[], FinanceToolkit], *, max_steps: int = 6):
        self.client = client
        self.toolkit_factory = toolkit_factory
        self.max_steps = max_steps

    def ask(
        self,
        question: str,
        history: list[dict[str, str]] | None = None,
        on_event: Callable[[str, dict[str, Any]], None] | None = None,
    ) -> AgentAnswer:
        """Répond à une question. `on_event(type, données)` reçoit la progression (utilisé par le flux SSE)."""
        emit = on_event or (lambda kind, data: None)
        if is_investment_advice_request(question):
            return AgentAnswer(question, refusal(question), refused=True)

        toolkit = self.toolkit_factory()
        # L'historique vient du client : seuls les tours « user » et « assistant » sont repris,
        # pour qu'aucun message ne puisse se faire passer pour la consigne système.
        history = [
            {"role": m["role"], "content": str(m.get("content", ""))[:4000]}
            for m in (history or [])[-20:]
            if isinstance(m, dict) and m.get("role") in ("user", "assistant")
        ]
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": SYSTEM_PROMPT},
            *(history or []),
            {"role": "user", "content": question},
        ]
        trace: list[ToolTrace] = []
        text: str | None = None
        steps = 0
        for step in range(1, self.max_steps + 1):
            steps = step
            reply = self.client.chat(messages, toolkit.schemas())
            if not reply.tool_calls:
                text = _normalize_refs((reply.content or "").strip())
                break
            messages.append(reply.as_message())
            for call in reply.tool_calls:
                emit("tool", {"name": call.name, "arguments": call.arguments})
                started = time.perf_counter()
                result = toolkit.dispatch(call.name, call.arguments)
                trace.append(ToolTrace(call.name, call.arguments, result, int((time.perf_counter() - started) * 1000)))
                messages.append(
                    {"role": "tool", "tool_call_id": call.id, "content": json.dumps(result, ensure_ascii=False)}
                )
        if text is None:
            text = STEP_LIMIT_ANSWER

        if answer_gives_advice(text):
            return AgentAnswer(question, refusal(question), refused=True, trace=trace, steps=steps)

        outputs = [json.dumps(t.result, ensure_ascii=False) for t in trace]
        cited = {int(n) for n in _REF.findall(text)}
        allowed = {str(n) for n in cited}
        ungrounded = ungrounded_numbers(_REF.sub("", text), outputs, allowed=allowed)
        if ungrounded:
            text += UNGROUNDED_NOTE.format(nums=", ".join(ungrounded))
        citations = [c.to_dict() for c in toolkit.citations.items if not cited or c.ref in cited]
        return AgentAnswer(question, text, citations, False, ungrounded, trace, steps)
