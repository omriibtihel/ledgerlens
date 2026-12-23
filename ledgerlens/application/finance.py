"""Cas d'usage : interroger les chiffres publiés et calculer des ratios.

Ce service est le cœur métier exposé à la fois par l'API (accès direct) et par
l'agent (appels d'outils). Il ne connaît ni HTTP ni le modèle de langage.
"""

from __future__ import annotations

from dataclasses import dataclass

from rapidfuzz import fuzz, process

from ..domain.errors import DataNotFound, UnknownCompany, UnknownMetric
from ..domain.models import Basis, Company, FigureRecord, SourceRef, StatementFormat
from ..domain.ratios import RATIOS, Input, RatioResult, compute
from ..domain.taxonomy import ITEMS_BY_KEY
from ..shared.text import normalize_query
from .ports import UnitOfWorkFactory


@dataclass(frozen=True)
class FigureResult:
    company: Company
    fiscal_year: int
    item: str
    label: str
    value: int
    basis: str
    source: SourceRef
    confidence: float


@dataclass(frozen=True)
class RatioOutcome:
    company: Company
    fiscal_year: int
    basis: str
    result: RatioResult


@dataclass(frozen=True)
class CompareRow:
    company_code: str
    value: float | int | None
    formatted: str | None
    sources: tuple[SourceRef, ...]
    error: str | None = None


# Postes de repli quand le poste demandé n'existe pas sous cette forme dans des états consolidés.
_CONSOLIDATED_FALLBACK = {"resultat_net": "resultat_net_groupe", "capitaux_propres": "capitaux_propres_groupe"}


def _rank(record: FigureRecord) -> tuple:
    # Chiffre publié dans les états de l'exercice même, avant un comparatif de l'année suivante,
    # puis la lecture la plus fiable.
    return (record.is_comparative, -record.confidence)


class FinanceService:
    def __init__(self, uow_factory: UnitOfWorkFactory):
        self.uow_factory = uow_factory

    # ------------------------------------------------------------ sociétés
    def companies(self) -> list[tuple[Company, list[int]]]:
        with self.uow_factory() as uow:
            return [
                (c, sorted({d.fiscal_year for d in uow.documents.for_company(c.code)})) for c in uow.companies.list()
            ]

    def resolve(self, name: str) -> Company:
        """Retrouve une société par son code, son nom ou un alias, avec tolérance aux fautes."""
        with self.uow_factory() as uow:
            companies = uow.companies.list()
        choices: dict[str, Company] = {}
        for c in companies:
            for alias in (c.code, c.name, *c.aliases):
                choices[normalize_query(alias).strip()] = c
        key = normalize_query(name).strip()
        if key in choices:
            return choices[key]
        match = process.extractOne(key, list(choices), scorer=fuzz.WRatio, score_cutoff=85)
        if not match:
            raise UnknownCompany(name)
        return choices[match[0]]

    def _basis(self, company: Company, year: int, basis: str) -> str:
        with self.uow_factory() as uow:
            available = {d.basis for d in uow.documents.for_company(company.code) if d.fiscal_year in (year, year + 1)}
        if basis in (Basis.INDIVIDUAL.value, Basis.CONSOLIDATED.value):
            if basis not in available:
                raise DataNotFound(f"pas d'états {basis} de {company.code} pour {year}")
            return basis
        for preferred in (Basis.CONSOLIDATED.value, Basis.INDIVIDUAL.value):
            if preferred in available:
                return preferred
        raise DataNotFound(f"aucun état financier de {company.code} pour {year}")

    def _format(self, company: Company) -> str:
        with self.uow_factory() as uow:
            formats = {d.statement_format for d in uow.documents.for_company(company.code)}
        return StatementFormat.BANK.value if StatementFormat.BANK.value in formats else StatementFormat.CORPORATE.value

    def _best(self, company: Company, item: str, year: int, basis: str) -> FigureRecord | None:
        with self.uow_factory() as uow:
            records = uow.figures.find(company.code, item, year, basis)
        return min(records, key=_rank) if records else None

    # -------------------------------------------------------------- chiffres
    def figure(self, company_name: str, year: int, item: str, basis: str = Basis.AUTO.value) -> FigureResult:
        if item not in ITEMS_BY_KEY:
            raise UnknownMetric(item, list(ITEMS_BY_KEY))
        company = self.resolve(company_name)
        chosen = self._basis(company, year, basis)
        record = self._best(company, item, year, chosen)
        if record is None and chosen == Basis.CONSOLIDATED.value and item in _CONSOLIDATED_FALLBACK:
            record = self._best(company, _CONSOLIDATED_FALLBACK[item], year, chosen)
        if record is None:
            raise DataNotFound(f"{ITEMS_BY_KEY[item].label} non trouvé pour {company.code} en {year} ({chosen})")
        return FigureResult(
            company,
            year,
            record.item,
            ITEMS_BY_KEY[record.item].label,
            record.value,
            chosen,
            SourceRef.of(record),
            record.confidence,
        )

    def ratio(self, company_name: str, year: int, key: str, basis: str = Basis.AUTO.value) -> RatioOutcome:
        if key not in RATIOS:
            raise UnknownMetric(key, list(RATIOS))
        company = self.resolve(company_name)
        chosen = self._basis(company, year, basis)

        def get(item: str, y: int) -> Input | None:
            record = self._best(company, item, y, chosen)
            return Input(item, y, record.value, SourceRef.of(record)) if record else None

        result = compute(key, year, get, sector=self._format(company), basis=chosen)
        return RatioOutcome(company, year, chosen, result)

    def compare(self, companies: list[str], year: int, metric: str, basis: str = Basis.AUTO.value) -> list[CompareRow]:
        if metric not in RATIOS and metric not in ITEMS_BY_KEY:
            raise UnknownMetric(metric, [*ITEMS_BY_KEY, *RATIOS])
        rows: list[CompareRow] = []
        for name in companies[:5]:
            try:
                if metric in RATIOS:
                    outcome = self.ratio(name, year, metric, basis)
                    r = outcome.result
                    rows.append(
                        CompareRow(
                            outcome.company.code,
                            r.value,
                            r.as_percent(),
                            tuple(i.source for i in r.inputs if i.source),
                            r.error,
                        )
                    )
                else:
                    f = self.figure(name, year, metric, basis)
                    rows.append(CompareRow(f.company.code, f.value, None, (f.source,)))
            except (UnknownCompany, DataNotFound) as exc:
                rows.append(CompareRow(name, None, None, (), str(exc)))
        return rows

    @staticmethod
    def metrics() -> dict:
        return {
            "postes": {k: v.label for k, v in ITEMS_BY_KEY.items()},
            "ratios": {
                k: {"libelle": r.label, "formule": r.formula, "description": r.description} for k, r in RATIOS.items()
            },
        }
