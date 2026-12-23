"""Reconstruction des tableaux : lignes, colonnes d'exercice et intitulés.

Méthode :
1. regrouper les mots en lignes d'après leur position verticale ;
2. repérer la ligne d'en-tête qui porte au moins deux dates d'exercice
   (« 31.12.2024 », « 31/12/2023 », « déc.-24 », « 2024 ») ; leur position
   horizontale définit les colonnes ;
3. pour chaque ligne suivante, rattacher chaque morceau de montant à la colonne
   la plus proche, et garder à gauche l'intitulé et la référence de note.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .amounts import is_amount_piece, parse_amount
from .readers import Word

MONTHS = {
    "janv": 1,
    "jan": 1,
    "fev": 2,
    "fevr": 2,
    "feb": 2,
    "mars": 3,
    "mar": 3,
    "avr": 4,
    "apr": 4,
    "mai": 5,
    "may": 5,
    "juin": 6,
    "jun": 6,
    "juil": 7,
    "jul": 7,
    "aout": 8,
    "aug": 8,
    "sept": 9,
    "sep": 9,
    "oct": 10,
    "nov": 11,
    "dec": 12,
    "decembre": 12,
    "juin.": 6,
}

_DATE_FULL = re.compile(r"^(\d{1,2})[./-](\d{1,2})[./-](\d{2}|\d{4})$")
_DATE_MONTH = re.compile(r"^([a-zéèûô]{3,9})\.?-?(\d{2}|\d{4})$", re.I)
_YEAR = re.compile(r"^(19|20)\d{2}$")
_NOTE = re.compile(r"^(\d{1,2}([.,]\d{1,2}){0,2}|[A-Z]{1,3}\d{1,2}(-\d{1,2})?|\(\d{1,2}\))$")


@dataclass
class Line:
    words: list[Word]

    @property
    def top(self) -> float:
        return min(w.top for w in self.words)

    @property
    def text(self) -> str:
        return " ".join(w.text for w in self.words)


@dataclass
class Column:
    x: float  # centre horizontal de la colonne
    right: float  # bord droit de l'en-tête
    year: int
    period: str  # « 2024-12-31 », « 2024-12 » ou « 2024 »


@dataclass
class Row:
    label: str
    note: str | None
    values: dict[str, int]  # période -> montant, dans l'unité du document
    raw: dict[str, str] = field(default_factory=dict)
    top: float = 0.0


def group_lines(words: list[Word], tolerance: float = 3.0) -> list[Line]:
    """Regroupe les mots dont les centres verticaux sont proches."""
    lines: list[list[Word]] = []
    for word in sorted(words, key=lambda w: (w.yc, w.x0)):
        if lines and abs(word.yc - _center(lines[-1])) <= tolerance:
            lines[-1].append(word)
        else:
            lines.append([word])
    return [Line(sorted(ws, key=lambda w: w.x0)) for ws in lines]


def _center(words: list[Word]) -> float:
    return sum(w.yc for w in words) / len(words)


def _strip_accents_lower(text: str) -> str:
    from ..shared.text import strip_accents

    return strip_accents(text).lower()


def parse_period(token: str) -> tuple[int, str] | None:
    """Exercice et période désignés par un jeton d'en-tête, ou None.

    >>> parse_period("31.12.2024"), parse_period("déc.-23"), parse_period("2025")
    ((2024, '2024-12-31'), (2023, '2023-12'), (2025, '2025'))
    """
    token = token.strip().strip(",;:")
    m = _DATE_FULL.match(token)
    if m:
        day, month, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
        year = year + 2000 if year < 100 else year
        if 1 <= month <= 12 and 1 <= day <= 31:
            return year, f"{year:04d}-{month:02d}-{day:02d}"
        return None
    m = _DATE_MONTH.match(_strip_accents_lower(token))
    if m and m.group(1).rstrip(".") in MONTHS:
        year = int(m.group(2))
        year = year + 2000 if year < 100 else year
        return year, f"{year:04d}-{MONTHS[m.group(1).rstrip('.')]:02d}"
    if _YEAR.match(token):
        return int(token), token
    return None


def period_year(token: str) -> int | None:
    parsed = parse_period(token)
    return parsed[0] if parsed else None


def find_columns(line: Line) -> list[Column] | None:
    """Colonnes d'exercice définies par une ligne d'en-tête, ou None si ce n'en est pas une.

    Une ligne d'en-tête porte au moins deux dates d'exercice différentes et peu d'autres mots
    (« Notes », « Note », « au »...). Les dates écrites en plusieurs mots
    (« 31 décembre 2024 ») sont repérées par leur année."""
    columns: list[Column] = []
    others = 0
    for word in line.words:
        parsed = parse_period(word.text)
        if parsed is not None and 1990 <= parsed[0] <= 2100:
            columns.append(Column(word.xc, word.x1, parsed[0], parsed[1]))
        else:
            others += 1
    years = [c.year for c in columns]
    periods = [c.period for c in columns]
    if len(columns) < 2 or len(set(periods)) < len(periods) or others > 8:
        return None
    # Des exercices comparés sont voisins ; deux nombres éloignés sont des montants.
    if max(years) - min(years) > 2:
        return None
    return sorted(columns, key=lambda c: c.x)


def _column_bounds(columns: list[Column]) -> tuple[float, list[float]]:
    """Bord gauche de la zone des montants et frontières entre colonnes."""
    xs = [c.x for c in columns]
    gaps = [b - a for a, b in zip(xs, xs[1:], strict=False)]
    width = min(gaps) if gaps else 80.0
    left_edge = xs[0] - width * 0.6
    borders = [(a + b) / 2 for a, b in zip(xs, xs[1:], strict=False)]
    return left_edge, borders


def parse_row(line: Line, columns: list[Column]) -> Row:
    """Sépare une ligne en intitulé, référence de note et montants par colonne."""
    left_edge, borders = _column_bounds(columns)
    label_words: list[str] = []
    cells: dict[int, list[str]] = {i: [] for i in range(len(columns))}
    for word in line.words:
        if word.xc < left_edge or not is_amount_piece(word.text):
            if word.xc >= left_edge and not cells_empty(cells):
                # Texte égaré dans la zone des montants : on l'ignore.
                continue
            label_words.append(word.text)
            continue
        index = sum(1 for b in borders if word.xc > b)
        cells[index].append(word.text)

    note = None
    if label_words and _NOTE.match(label_words[-1]) and len(label_words) > 1:
        note = label_words.pop()
    values: dict[str, int] = {}
    raw: dict[str, str] = {}
    for index, pieces in cells.items():
        if not pieces:
            continue
        value, text, leftover = _read_cell(pieces)
        if leftover and note is None and _NOTE.match(" ".join(leftover)):
            # Une référence de note trop proche de la première colonne y a été rangée.
            note = " ".join(leftover)
        if value is not None:
            values[columns[index].period] = value
            raw[columns[index].period] = text
    return Row(" ".join(label_words).strip(), note, values, raw, line.top)


def _read_cell(pieces: list[str]) -> tuple[int | None, str, list[str]]:
    """Montant d'une cellule. Si la cellule ne se lit pas en entier, on garde le plus long
    suffixe valide : les jetons de tête sont alors une référence de note mal placée."""
    for start in range(len(pieces)):
        text = " ".join(pieces[start:])
        value = parse_amount(text)
        if value is not None:
            return value, text, pieces[:start]
    return None, "", pieces


def cells_empty(cells: dict[int, list[str]]) -> bool:
    return all(not v for v in cells.values())


_CONNECTORS = {"et", "de", "des", "du", "la", "le", "les", "aux", "au", "a", "à", "sur", "en", "par"}


def merge_wrapped_labels(rows: list[Row]) -> list[Row]:
    """Recolle les intitulés écrits sur deux lignes, dont seule la seconde porte les montants.

    Un titre de section en majuscules (« ACTIFS NON COURANTS ») n'est jamais recollé."""
    merged: list[Row] = []
    for row in rows:
        if merged:
            prev = merged[-1]
            prev_open = prev.label and not prev.values and not prev.label.isupper()
            last_word = prev.label.split()[-1].lower() if prev.label else ""
            continues = row.label[:1].islower() or last_word in _CONNECTORS or prev.label.endswith(",")
            if prev_open and row.values and row.label and continues:
                merged[-1] = Row(f"{prev.label} {row.label}", row.note, row.values, row.raw, prev.top)
                continue
        merged.append(row)
    return merged


def extract_rows(lines: list[Line]) -> list[tuple[list[Column], list[Row]]]:
    """Découpe une page en tableaux : chaque en-tête d'exercice ouvre un nouveau tableau."""
    tables: list[tuple[list[Column], list[Row]]] = []
    columns: list[Column] | None = None
    rows: list[Row] = []
    for line in lines:
        header = find_columns(line)
        if header:
            if columns is not None:
                tables.append((columns, merge_wrapped_labels(rows)))
            columns, rows = header, []
            continue
        if columns is None:
            continue
        row = parse_row(line, columns)
        if row.label or row.values:
            rows.append(row)
    if columns is not None:
        tables.append((columns, merge_wrapped_labels(rows)))
    return tables
