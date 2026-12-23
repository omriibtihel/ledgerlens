"""Chaîne d'extraction : PDF -> chiffres normalisés.

Étapes, chacune dans son module et testable seule :

    lecture (readers) -> lignes et colonnes (layout) -> type d'état (statements)
    -> unité (units) -> correspondance des intitulés (domain.taxonomy)
    -> contrôles comptables (checks)

`StatementExtractor` assemble ces étapes. Il ne connaît ni la base de données ni
l'API : il prend un fichier, il rend un `ExtractionResult`.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path

from ..domain.taxonomy import ITEMS_BY_KEY, match_item
from .checks import run_checks
from .layout import Column, Line, Row, extract_rows, find_columns, group_lines
from .readers import PageWords, PdfLoader, TesseractOcrReader
from .statements import classify_page, detect_basis, detect_sector
from .units import detect_scale

log = logging.getLogger(__name__)

STATEMENTS_WITH_ITEMS = ("bilan", "resultat")


@dataclass
class ExtractedFigure:
    item: str
    fiscal_year: int
    period: str
    value: int  # en dinars
    printed: str  # montant tel qu'imprimé
    scale: int
    page: int
    label: str
    statement: str
    method: str
    confidence: float
    is_comparative: bool = False  # chiffre de la colonne N-1

    @property
    def item_label(self) -> str:
        return ITEMS_BY_KEY[self.item].label


@dataclass
class ExtractionResult:
    figures: list[ExtractedFigure]
    sector: str
    basis: str
    fiscal_year: int | None
    scale: int | None
    pages: int
    ocr_pages: list[int]
    page_texts: dict[int, str] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)

    def get(self, item: str, year: int | None = None) -> ExtractedFigure | None:
        year = year or self.fiscal_year
        return next((f for f in self.figures if f.item == item and f.fiscal_year == year), None)


class StatementExtractor:
    def __init__(self, loader: PdfLoader | None = None):
        self.loader = loader or PdfLoader(ocr_reader=TesseractOcrReader())

    def extract(self, path: str | Path) -> ExtractionResult:
        return self.extract_pages(self.loader.load(path))

    def extract_pages(self, pages: list[PageWords]) -> ExtractionResult:
        sector = detect_sector(" ".join(p.text for p in pages))
        basis = detect_basis(" ".join(p.text for p in pages[:3]))
        doc_scale = next((s for p in pages if (s := detect_scale(p.text))), None)

        figures: list[ExtractedFigure] = []
        warnings: list[str] = []
        seen: set[tuple[str, str]] = set()
        current_statement: str | None = None

        for page in pages:
            lines = group_lines(page.words)
            page_statement = classify_page(page.text)
            scale = detect_scale(page.text) or doc_scale
            headers = [i for i, line in enumerate(lines) if find_columns(line) is not None]
            previous_end = 0
            for table_index, (columns, rows) in enumerate(extract_rows(lines)):
                header_index = headers[table_index]
                statement = _title_above(lines, header_index, previous_end) or page_statement or current_statement
                previous_end = header_index + 1
                if statement is not None:
                    current_statement = statement
                if statement not in STATEMENTS_WITH_ITEMS:
                    continue
                if scale is None:
                    warnings.append(f"page {page.number} : unité non trouvée, montants supposés en dinars")
                for row in rows:
                    figures.extend(_row_figures(row, columns, statement, sector, scale or 1, page, seen))

        unread = [p.number for p in pages if p.error]
        if unread:
            warnings.append(
                f"pages scannées non lues {unread} : OCR indisponible ({pages[unread[0] - 1].error}). "
                "Installer Tesseract (langue fra) et Poppler, puis relancer."
            )
        fiscal_year = max((f.fiscal_year for f in figures), default=None)
        for figure in figures:
            figure.is_comparative = figure.fiscal_year != fiscal_year
        warnings.extend(run_checks(figures))
        if sector == "insurance":
            warnings.append("format assurance : schéma d'extraction pas encore pris en charge")
        return ExtractionResult(
            figures=figures,
            sector=sector,
            basis=basis,
            fiscal_year=fiscal_year,
            scale=doc_scale,
            pages=len(pages),
            ocr_pages=[p.number for p in pages if p.method == "ocr"],
            page_texts={p.number: p.text for p in pages},
            warnings=warnings,
        )


def extract_pdf(path: str | Path, *, ocr: bool = True, ocr_lang: str = "fra") -> ExtractionResult:
    """Raccourci pour un usage ponctuel (tests, carnets)."""
    loader = PdfLoader(ocr_reader=TesseractOcrReader(ocr_lang) if ocr else None)
    return StatementExtractor(loader).extract(path)


def _title_above(lines: list[Line], header_index: int, stop_index: int) -> str | None:
    """Titre d'état (« BILAN », « ETAT DE RESULTAT ») dans les lignes qui précèdent un en-tête."""
    start = max(stop_index, header_index - 10)
    text = " ".join(line.text for line in lines[start:header_index])
    return classify_page(text) if text else None


def _row_figures(
    row: Row,
    columns: list[Column],
    statement: str,
    sector: str,
    scale: int,
    page: PageWords,
    seen: set[tuple[str, str]],
) -> list[ExtractedFigure]:
    if not row.values:
        return []
    item = match_item(row.label, statement, sector)
    if item is None:
        return []
    by_period = {c.period: c for c in columns}
    out: list[ExtractedFigure] = []
    for period, value in row.values.items():
        key = (item.key, period)
        if key in seen:  # le premier intitulé rencontré est celui de l'état ; les suivants viennent des notes
            continue
        seen.add(key)
        out.append(
            ExtractedFigure(
                item=item.key,
                fiscal_year=by_period[period].year,
                period=period,
                value=value * scale,
                printed=row.raw.get(period, str(value)),
                scale=scale,
                page=page.number,
                label=row.label,
                statement=statement,
                method=page.method,
                confidence=0.95 if page.method == "text" else 0.8,
            )
        )
    return out


def summarize(result: ExtractionResult) -> str:
    """Résumé lisible d'une extraction, pour la ligne de commande."""
    lines = [
        f"Format : {result.sector} | base : {result.basis} | exercice : {result.fiscal_year} "
        f"| unité : {result.scale or '?'} | pages : {result.pages} (OCR : {result.ocr_pages or 'aucune'})"
    ]
    for f in sorted(result.figures, key=lambda f: (f.statement, f.item, -f.fiscal_year)):
        lines.append(
            f"  {f.item:<32} {f.fiscal_year}  {f'{f.value:,}'.replace(',', ' '):>18}  p.{f.page}  [{f.method}, {f.confidence:.2f}]  « {f.label} »"
        )
    lines.extend(f"  ! {w}" for w in result.warnings)
    return "\n".join(lines)
