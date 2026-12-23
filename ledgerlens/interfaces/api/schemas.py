"""Contrats de l'API (Pydantic) : ce que le front-end reçoit, documenté dans /docs (OpenAPI)."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class SourceOut(BaseModel):
    document: str
    url: str
    page: int
    label: str = ""
    printed: str = ""
    scale: int = 1
    method: str = "text"
    basis: str
    is_comparative: bool = False


class CompanyOut(BaseModel):
    code: str
    name: str
    sector: str
    fiscal_years: list[int]


class FigureOut(BaseModel):
    company: str
    fiscal_year: int
    item: str
    label: str
    value_dt: int
    formatted: str
    basis: str
    confidence: float
    source: SourceOut


class RatioInputOut(BaseModel):
    item: str
    fiscal_year: int
    value_dt: int
    source: SourceOut | None


class RatioOut(BaseModel):
    company: str
    fiscal_year: int
    ratio: str
    label: str
    formula: str
    basis: str
    value: float | None
    formatted: str | None
    error: str | None = None
    inputs: list[RatioInputOut]


class CompareRowOut(BaseModel):
    company: str
    value: float | None
    formatted: str | None
    error: str | None = None
    sources: list[SourceOut]


class SearchHitOut(BaseModel):
    company: str
    fiscal_year: int
    page: int
    snippet: str
    score: float
    document: str
    url: str


class AskIn(BaseModel):
    question: str = Field(min_length=2, max_length=1000)
    history: list[dict[str, str]] = Field(default_factory=list, max_length=20)


class AskOut(BaseModel):
    question: str
    answer: str
    refused: bool
    citations: list[dict[str, Any]]
    ungrounded: list[str]
    tools_used: list[str]
    steps: int
