"""Adaptateurs du port `ChatClient`.

`OpenAICompatClient` parle à toute API compatible OpenAI (Groq par défaut).
`ScriptedClient` rejoue des réponses préparées : les tests de l'agent tournent
sans réseau, sans clé et de façon reproductible.
"""

from __future__ import annotations

import json
from typing import Any

from ..application.ports import LLMReply, ToolCall
from ..domain.errors import ConfigurationError


class OpenAICompatClient:
    def __init__(self, *, model: str, base_url: str, api_key: str, temperature: float = 0.0, timeout: float = 60.0):
        if not api_key:
            raise ConfigurationError("clé API absente : définir GROQ_API_KEY dans .env (voir .env.example)")
        from openai import OpenAI

        self.model = model
        self.temperature = temperature
        self.client = OpenAI(base_url=base_url, api_key=api_key, timeout=timeout)

    def chat(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> LLMReply:
        response = self.client.chat.completions.create(
            model=self.model, messages=messages, tools=tools, tool_choice="auto", temperature=self.temperature
        )
        message = response.choices[0].message
        calls = []
        for call in message.tool_calls or []:
            try:
                arguments = json.loads(call.function.arguments or "{}")
            except json.JSONDecodeError:
                arguments = {"_arguments_invalides": call.function.arguments}
            calls.append(ToolCall(call.id, call.function.name, arguments))
        return LLMReply(message.content, calls)


class ScriptedClient:
    """Rejoue une liste de réponses et garde les messages reçus, pour les assertions."""

    def __init__(self, replies: list[LLMReply]):
        self.replies = list(replies)
        self.received: list[list[dict[str, Any]]] = []

    def chat(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> LLMReply:
        self.received.append([dict(m) for m in messages])
        return self.replies.pop(0) if self.replies else LLMReply("(fin du scénario)")
