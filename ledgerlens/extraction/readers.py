"""Lecture des mots d'un PDF avec leur position : couche texte ou OCR.

Patron Stratégie : `PageReader` est l'interface commune ; `TextLayerReader` lit
la couche texte (pdfplumber), `TesseractOcrReader` lit l'image de la page.
`PdfLoader` choisit, page par page : une page presque vide de texte est un scan
et passe à l'OCR. Les deux stratégies renvoient des mots positionnés en points
PDF, si bien que la suite du traitement ne sait pas, et n'a pas à savoir,
comment la page a été lue.

Garder la position de chaque mot est le choix central de l'extraction : c'est
elle qui dit à quelle colonne (exercice N ou N-1) appartient un nombre.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

import pdfplumber

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Word:
    text: str
    x0: float
    x1: float
    top: float
    bottom: float

    @property
    def xc(self) -> float:
        return (self.x0 + self.x1) / 2

    @property
    def yc(self) -> float:
        return (self.top + self.bottom) / 2


@dataclass
class PageWords:
    number: int  # à partir de 1
    words: list[Word]
    width: float
    height: float
    method: str  # « text » ou « ocr »
    text: str = field(default="")
    error: str | None = None  # page scannée qui n'a pas pu être lue


class OcrUnavailable(RuntimeError):
    """Tesseract ou Poppler absent, ou OCR en échec sur une page."""


class PageReader(Protocol):
    """Stratégie de lecture d'une page."""

    method: str

    def read(self, path: Path, page: pdfplumber.page.Page, number: int) -> list[Word]: ...


class TextLayerReader:
    method = "text"

    def read(self, path: Path, page, number: int) -> list[Word]:
        raw = page.extract_words(x_tolerance=1.5, y_tolerance=3, keep_blank_chars=False)
        return [Word(w["text"], float(w["x0"]), float(w["x1"]), float(w["top"]), float(w["bottom"])) for w in raw]


class TesseractOcrReader:
    """OCR Tesseract ; les coordonnées en pixels sont ramenées en points PDF."""

    method = "ocr"

    def __init__(self, lang: str = "fra", dpi: int = 300):
        self.lang = lang
        self.dpi = dpi

    def read(self, path: Path, page, number: int) -> list[Word]:
        try:
            import pytesseract
            from pdf2image import convert_from_path
        except ImportError as exc:  # pragma: no cover
            raise OcrUnavailable("modules pytesseract et pdf2image non installés") from exc
        try:
            images = convert_from_path(str(path), dpi=self.dpi, first_page=number, last_page=number)
            if not images:
                return []
            image = images[0]
            data = pytesseract.image_to_data(
                image, lang=self.lang, config="--psm 6", output_type=pytesseract.Output.DICT
            )
        except Exception as exc:  # Tesseract ou Poppler absent du PATH, langue non installée...
            raise OcrUnavailable(f"{type(exc).__name__} : {exc}".strip(" :")) from exc
        scale = float(page.width) / image.width
        words: list[Word] = []
        for text, left, top, w, h, conf in zip(
            data["text"], data["left"], data["top"], data["width"], data["height"], data["conf"], strict=True
        ):
            text = (text or "").strip()
            try:
                confidence = float(conf)
            except (TypeError, ValueError):
                confidence = -1.0
            if text and confidence >= 0:
                words.append(Word(text, left * scale, (left + w) * scale, top * scale, (top + h) * scale))
        return words


class PdfLoader:
    """Charge un PDF page par page avec la première stratégie qui rend assez de texte."""

    def __init__(
        self, text_reader: PageReader | None = None, ocr_reader: PageReader | None = None, min_text_chars: int = 40
    ):
        self.text_reader = text_reader or TextLayerReader()
        self.ocr_reader = ocr_reader
        self.min_text_chars = min_text_chars

    def load(self, path: str | Path) -> list[PageWords]:
        path = Path(path)
        pages: list[PageWords] = []
        ocr_error: str | None = None  # une fois l'OCR en échec, inutile de réessayer page après page
        with pdfplumber.open(path) as pdf:
            for number, page in enumerate(pdf.pages, start=1):
                words = self.text_reader.read(path, page, number)
                method, error = self.text_reader.method, None
                if self.ocr_reader and sum(len(w.text) for w in words) < self.min_text_chars:
                    method = self.ocr_reader.method
                    if ocr_error is None:
                        try:
                            words = self.ocr_reader.read(path, page, number)
                        except OcrUnavailable as exc:
                            ocr_error = str(exc)
                            log.warning("OCR impossible (%s) : les pages scannées seront ignorées", exc)
                    if ocr_error is not None:
                        words, error = [], ocr_error
                text = " ".join(w.text for w in sorted(words, key=lambda w: (round(w.top), w.x0)))
                pages.append(PageWords(number, words, float(page.width), float(page.height), method, text, error))
        return pages


def load_pages(path: str | Path, *, ocr: bool = True, ocr_lang: str = "fra") -> list[PageWords]:
    """Raccourci : couche texte, et OCR pour les pages scannées si `ocr` est vrai."""
    return PdfLoader(ocr_reader=TesseractOcrReader(ocr_lang) if ocr else None).load(path)
