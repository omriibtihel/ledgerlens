"""Cas d'usage : chercher dans le texte des documents (notes, commentaires)."""

from __future__ import annotations

from ..domain.models import SearchHit
from .finance import FinanceService
from .ports import SearchIndex


class DocumentSearchService:
    def __init__(self, index: SearchIndex, finance: FinanceService):
        self.index = index
        self.finance = finance

    def search(self, query: str, company: str | None = None, k: int = 4) -> list[SearchHit]:
        code = self.finance.resolve(company).code if company else None
        return self.index.search(query, company_code=code, k=max(1, min(k, 8)))
