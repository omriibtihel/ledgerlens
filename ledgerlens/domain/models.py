"""Objets du domaine : ce que l'application manipule, indépendamment de la base de données.

Les dépôts (couche infrastructure) convertissent les lignes SQL en ces objets ;
les services et l'agent ne voient jamais SQLAlchemy.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum


class Basis(StrEnum):
    INDIVIDUAL = "individual"
    CONSOLIDATED = "consolidated"
    AUTO = "auto"


class StatementFormat(StrEnum):
    CORPORATE = "corporate"
    BANK = "bank"
    INSURANCE = "insurance"


@dataclass(frozen=True)
class Company:
    code: str
    name: str
    sector: str = ""
    aliases: tuple[str, ...] = ()


@dataclass(frozen=True)
class DocumentInfo:
    company_code: str
    fiscal_year: int
    basis: str
    filename: str
    url: str = ""
    period: str = "annual"
    statement_format: str = StatementFormat.CORPORATE.value
    pages: int = 0
    ocr_pages: tuple[int, ...] = ()
    warnings: tuple[str, ...] = ()
    sha256: str = ""
    id: int | None = None


@dataclass(frozen=True)
class FigureRecord:
    """Un chiffre publié : un poste, pour un exercice, lu à une page d'un document."""

    company_code: str
    fiscal_year: int
    item: str
    value: int  # en dinars
    printed: str
    scale: int
    page: int
    label: str
    statement: str
    method: str  # « text » ou « ocr »
    confidence: float
    is_comparative: bool
    document: DocumentInfo


@dataclass(frozen=True)
class PassageRecord:
    document: DocumentInfo
    page: int
    text: str


@dataclass(frozen=True)
class SourceRef:
    """Ce qu'il faut pour vérifier un chiffre : document, page, intitulé, unité."""

    company_code: str
    fiscal_year: int
    basis: str
    document: str
    url: str
    page: int
    label: str = ""
    printed: str = ""
    scale: int = 1
    method: str = "text"
    is_comparative: bool = False

    @classmethod
    def of(cls, figure: FigureRecord) -> SourceRef:
        d = figure.document
        return cls(
            figure.company_code,
            figure.fiscal_year,
            d.basis,
            d.filename,
            d.url,
            figure.page,
            figure.label,
            figure.printed,
            figure.scale,
            figure.method,
            figure.is_comparative,
        )


@dataclass(frozen=True)
class SearchHit:
    company_code: str
    document: DocumentInfo
    page: int
    snippet: str
    score: float


@dataclass
class IngestReport:
    company_code: str
    fiscal_year: int
    basis: str
    figures: int
    ocr_pages: list[int] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
