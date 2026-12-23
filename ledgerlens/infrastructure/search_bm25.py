"""Adaptateur de recherche documentaire : BM25 sur le texte des pages.

Première version du port `SearchIndex`, sans dépendance externe. L'étape 2 du
planning ajoute un adaptateur vectoriel (bge-m3 + pgvector) et fusionne les deux
classements (RRF) ; les services n'auront pas à changer.
"""

from __future__ import annotations

import math
import re
from collections import Counter

from ..application.ports import UnitOfWorkFactory
from ..domain.models import SearchHit
from ..shared.text import normalize_query

_TOKEN = re.compile(r"[a-z0-9\u0600-\u06ff]+")
STOPWORDS = frozenset(
    {
        "le",
        "la",
        "les",
        "de",
        "des",
        "du",
        "un",
        "une",
        "et",
        "en",
        "a",
        "au",
        "aux",
        "l",
        "d",
        "s",
        "par",
        "pour",
        "sur",
        "dans",
        "est",
        "sont",
        "qui",
        "que",
        "quoi",
        "ce",
        "cette",
        "ces",
        "se",
        "sa",
        "son",
        "ses",
        "il",
        "elle",
        "ils",
        "on",
        "ne",
        "pas",
        "plus",
        "ou",
        "comment",
        "pourquoi",
        "quel",
        "quelle",
        "quels",
        "quelles",
        "avec",
        "the",
        "of",
        "and",
    }
)


def tokenize(text: str) -> list[str]:
    return [t for t in _TOKEN.findall(normalize_query(text)) if t not in STOPWORDS and len(t) > 1]


def _snippet(text: str, terms: set[str], width: int = 320) -> str:
    norm = normalize_query(text)
    positions = [p for t in terms if (p := norm.find(t)) >= 0]
    start = max(0, min(positions) - 80) if positions else 0
    snippet = text[start : start + width].strip()
    return ("… " if start else "") + snippet + (" …" if start + width < len(text) else "")


class Bm25SearchIndex:
    """BM25 calculé à la demande ; suffisant pour quelques milliers de pages."""

    def __init__(self, uow_factory: UnitOfWorkFactory, k1: float = 1.5, b: float = 0.75):
        self.uow_factory = uow_factory
        self.k1, self.b = k1, b

    def search(self, query: str, *, company_code: str | None = None, k: int = 5) -> list[SearchHit]:
        with self.uow_factory() as uow:
            passages = uow.passages.all(company_code)
        if not passages:
            return []
        docs = [tokenize(p.text) for p in passages]
        n = len(docs)
        avg = sum(len(d) for d in docs) / n or 1.0
        df = Counter(t for d in docs for t in set(d))
        terms = set(tokenize(query))
        scored: list[tuple[float, int]] = []
        for i, tokens in enumerate(docs):
            tf = Counter(tokens)
            score = 0.0
            for term in terms & tf.keys():
                idf = math.log(1 + (n - df[term] + 0.5) / (df[term] + 0.5))
                score += (
                    idf * tf[term] * (self.k1 + 1) / (tf[term] + self.k1 * (1 - self.b + self.b * len(tokens) / avg))
                )
            if score > 0:
                scored.append((score, i))
        scored.sort(reverse=True)
        return [
            SearchHit(
                passages[i].document.company_code,
                passages[i].document,
                passages[i].page,
                _snippet(passages[i].text, terms),
                round(score, 3),
            )
            for score, i in scored[:k]
        ]
