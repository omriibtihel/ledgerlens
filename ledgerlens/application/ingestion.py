"""Cas d'usage : enregistrer les sociétés et ingérer les états financiers."""

from __future__ import annotations

import csv
import hashlib
import logging
from dataclasses import dataclass, field, replace
from pathlib import Path

from ..domain.models import Basis, Company, DocumentInfo, IngestReport
from ..extraction.pipeline import ExtractionResult, StatementExtractor
from .ports import UnitOfWorkFactory

log = logging.getLogger(__name__)


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parse_basis(value: str | None) -> str | None:
    v = (value or "").strip().lower()
    if v.startswith("consol"):
        return Basis.CONSOLIDATED.value
    if v.startswith("indiv"):
        return Basis.INDIVIDUAL.value
    return None


@dataclass
class ManifestReport:
    ingested: list[IngestReport] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)
    failed: list[tuple[str, str]] = field(default_factory=list)


class IngestionService:
    def __init__(self, uow_factory: UnitOfWorkFactory, extractor: StatementExtractor):
        self.uow_factory = uow_factory
        self.extractor = extractor

    def load_companies(self, csv_path: str | Path) -> int:
        """`data/societes.csv` : code, nom, secteur, alias (séparés par « ; »)."""
        count = 0
        with open(csv_path, newline="", encoding="utf-8") as fh, self.uow_factory() as uow:
            for row in csv.DictReader(fh):
                code = (row.get("code") or "").strip().upper()
                if not code:
                    continue
                aliases = tuple(a.strip() for a in (row.get("alias") or "").split(";") if a.strip())
                uow.companies.upsert(Company(code, row["nom"].strip(), (row.get("secteur") or "").strip(), aliases))
                count += 1
            uow.commit()
        return count

    def ingest_file(
        self,
        path: str | Path,
        company_code: str,
        *,
        fiscal_year: int | None = None,
        basis: str | None = None,
        period: str = "annual",
        url: str = "",
        result: ExtractionResult | None = None,
    ) -> IngestReport:
        """Extrait un PDF et l'enregistre. Le document déjà présent pour la même société,
        le même exercice, la même période et la même base est remplacé (ingestion idempotente)."""
        path = Path(path)
        result = result or self.extractor.extract(path)
        year = fiscal_year or result.fiscal_year
        if year is None:
            raise ValueError(f"{path.name} : exercice introuvable, le préciser")
        basis = basis or result.basis
        code = company_code.upper()

        with self.uow_factory() as uow:
            existing = uow.documents.find(code, year, period, basis)
            if existing is not None:
                uow.documents.delete(existing)
            document = uow.documents.add(
                DocumentInfo(
                    company_code=code,
                    fiscal_year=year,
                    basis=basis,
                    filename=path.name,
                    url=url,
                    period=period,
                    statement_format=result.sector,
                    pages=result.pages,
                    ocr_pages=tuple(result.ocr_pages),
                    warnings=tuple(result.warnings),
                    sha256=sha256_of(path),
                )
            )
            figures = [replace(f, is_comparative=f.fiscal_year != year) for f in result.figures]
            count = uow.figures.add_many(document, figures)
            uow.passages.add_many(document, result.page_texts)
            uow.commit()
        log.info("%s %s %s : %d chiffres", code, year, basis, count)
        return IngestReport(code, year, basis, count, list(result.ocr_pages), list(result.warnings))

    def ingest_manifest(self, manifest: str | Path, raw_dir: str | Path) -> ManifestReport:
        """`data/documents.csv` : code, exercice, periode, base, url, fichier (dans raw_dir/<code>/)."""
        raw_dir = Path(raw_dir)
        report = ManifestReport()
        with open(manifest, newline="", encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
        for row in rows:
            code = row["code"].strip().upper()
            path = raw_dir / code / row["fichier"].strip()
            if not path.exists():
                report.missing.append(str(path))
                continue
            try:
                report.ingested.append(
                    self.ingest_file(
                        path,
                        code,
                        fiscal_year=int(row["exercice"]),
                        basis=parse_basis(row.get("base")),
                        period=(row.get("periode") or "").strip() or "annual",
                        url=(row.get("url") or "").strip(),
                    )
                )
            except Exception as exc:  # un document en échec ne doit pas bloquer les autres
                log.exception("échec de l'ingestion de %s", path.name)
                report.failed.append((str(path), str(exc)))
        return report
