"""Ports : les interfaces dont la couche application a besoin.

Architecture hexagonale (ports et adaptateurs) : les services ne dépendent que
de ces protocoles. Les adaptateurs concrets (SQLAlchemy, BM25, Groq) vivent dans
`ledgerlens.infrastructure` et sont branchés dans `ledgerlens.bootstrap`. On
peut ainsi remplacer SQLite par PostgreSQL, ou BM25 par une recherche
vectorielle, sans toucher à la logique métier ; et tester cette logique avec des
doublures en mémoire.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any, Protocol

from ..domain.models import Company, DocumentInfo, FigureRecord, PassageRecord, SearchHit
from ..extraction.pipeline import ExtractedFigure


class CompanyRepository(Protocol):
    def get(self, code: str) -> Company | None: ...
    def list(self) -> list[Company]: ...
    def upsert(self, company: Company) -> None: ...


class DocumentRepository(Protocol):
    def find(self, company_code: str, fiscal_year: int, period: str, basis: str) -> DocumentInfo | None: ...
    def add(self, document: DocumentInfo) -> DocumentInfo: ...
    def delete(self, document: DocumentInfo) -> None: ...
    def for_company(self, company_code: str) -> list[DocumentInfo]: ...


class FigureRepository(Protocol):
    def add_many(self, document: DocumentInfo, figures: Iterable[ExtractedFigure]) -> int: ...
    def find(self, company_code: str, item: str, fiscal_year: int, basis: str | None = None) -> list[FigureRecord]: ...


class PassageRepository(Protocol):
    def add_many(self, document: DocumentInfo, pages: dict[int, str]) -> int: ...
    def all(self, company_code: str | None = None) -> list[PassageRecord]: ...


class UnitOfWork(Protocol):
    """Unité de travail : une transaction, et les dépôts qui y participent.

    with uow_factory() as uow:
        uow.documents.add(...)
        uow.commit()
    """

    companies: CompanyRepository
    documents: DocumentRepository
    figures: FigureRepository
    passages: PassageRepository

    def __enter__(self) -> UnitOfWork: ...
    def __exit__(self, *exc: object) -> None: ...
    def commit(self) -> None: ...
    def rollback(self) -> None: ...


class UnitOfWorkFactory(Protocol):
    def __call__(self) -> UnitOfWork: ...


class SearchIndex(Protocol):
    def search(self, query: str, *, company_code: str | None = None, k: int = 5) -> list[SearchHit]: ...


# ---------------------------------------------------------------- modèle de langage


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass
class LLMReply:
    content: str | None
    tool_calls: list[ToolCall] = field(default_factory=list)

    def as_message(self) -> dict[str, Any]:
        """Message « assistant » à renvoyer au modèle au tour suivant."""
        message: dict[str, Any] = {"role": "assistant", "content": self.content or ""}
        if self.tool_calls:
            message["tool_calls"] = [
                {
                    "id": c.id,
                    "type": "function",
                    "function": {"name": c.name, "arguments": json.dumps(c.arguments, ensure_ascii=False)},
                }
                for c in self.tool_calls
            ]
        return message


class ChatClient(Protocol):
    def chat(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> LLMReply: ...
