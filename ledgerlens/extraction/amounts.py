"""Lecture des montants tels qu'ils sont imprimés dans les états financiers tunisiens.

Les montants s'écrivent par groupes de trois chiffres séparés par des espaces
(« 1 396 203 653 »), les valeurs négatives entre parenthèses (« (97 425) ») ou
précédées d'un signe moins, et un tiret seul signifie « néant ».

Quand on ne connaît pas la position des colonnes (ligne de texte brut), une suite
de groupes peut se couper de plusieurs façons : « 665 693 193 170 » vaut soit un
seul nombre, soit 665 693 et 193 170. `candidate_splits` énumère toutes les
coupes valides ; c'est l'appelant qui choisit, à l'aide d'un indice extérieur
(nombre de colonnes attendu, pourcentage de variation imprimé, etc.).
"""

from __future__ import annotations

import re
from collections.abc import Iterable

from ..shared.text import normalize_spaces

DASHES = "-\u2013\u2014\u2212"
_LONE_DASH = re.compile(rf"^[{DASHES}]+$")
_THOUSANDS_DOTTED = re.compile(r"^\d{1,3}([.,]\d{3})+$")
_DIGITS = re.compile(r"^\d+$")

# Un « morceau » de montant tel qu'il apparaît entre deux espaces.
_PIECE = re.compile(rf"^\(?[{DASHES}]?\d{{1,3}}\)?$|^[{DASHES}]$")


def parse_amount(text: str) -> int | None:
    """Convertit un montant imprimé en entier (dans l'unité du document).

    >>> parse_amount("1 396 203 653")
    1396203653
    >>> parse_amount("(97 425)")
    -97425
    >>> parse_amount("-20 975 359")
    -20975359
    >>> parse_amount("-")
    0
    >>> parse_amount("3.19") is None
    True
    """
    t = normalize_spaces(text)
    if not t:
        return None
    if _LONE_DASH.match(t):
        return 0
    negative = False
    if t.startswith("(") and t.endswith(")"):
        negative, t = True, t[1:-1].strip()
    if t and t[0] in DASHES:
        negative, t = True, t[1:].strip()
    if t.endswith(")") and not t.startswith("("):  # « 97 425) » coupé par l'OCR
        t = t[:-1]
    compact = t.replace(" ", "")
    if _THOUSANDS_DOTTED.match(compact):
        compact = re.sub(r"[.,]", "", compact)
    elif " " in t:
        groups = t.split(" ")
        # Groupes de trois chiffres après le premier, sinon ce n'est pas un montant.
        if not (1 <= len(groups[0]) <= 3 and all(len(g) == 3 for g in groups[1:])):
            return None
    if not _DIGITS.match(compact):
        return None
    value = int(compact)
    return -value if negative else value


def is_amount_piece(token: str) -> bool:
    """Vrai si le jeton peut faire partie d'un montant (« 396 », « (97 », « 425) », « - »)."""
    return bool(_PIECE.match(token.strip()))


def _valid_number(pieces: list[str]) -> bool:
    if not pieces:
        return False
    if len(pieces) == 1:
        return parse_amount(pieces[0]) is not None
    first, rest = pieces[0], pieces[1:]
    if _LONE_DASH.match(first.strip()):
        return False
    # Une parenthèse ou un signe ne peut ouvrir que le premier groupe
    # et une parenthèse fermante ne peut terminer que le dernier.
    if any(p.startswith("(") or p[:1] in DASHES for p in rest):
        return False
    if any(p.endswith(")") for p in pieces[:-1]):
        return False
    core_first = first.lstrip("(").lstrip(DASHES)
    core_rest = [p.rstrip(")") for p in rest]
    if not (1 <= len(core_first) <= 3 and core_first.isdigit()):
        return False
    if not all(len(p) == 3 and p.isdigit() for p in core_rest):
        return False
    opened = first.startswith("(")
    closed = pieces[-1].endswith(")")
    return opened == closed


def candidate_splits(tokens: list[str], count: int) -> list[list[int]]:
    """Toutes les façons de lire `tokens` comme exactement `count` montants.

    >>> candidate_splits(["665", "693", "193", "170"], 2)
    [[665, 693193170], [665693, 193170], [665693193, 170]]
    >>> candidate_splits(["44", "047", "290", "44", "047", "290"], 2)
    [[44047290, 44047290]]
    """
    results: list[list[int]] = []

    def walk(start: int, remaining: int, acc: list[int]) -> None:
        if remaining == 0:
            if start == len(tokens):
                results.append(list(acc))
            return
        for end in range(start + 1, len(tokens) + 1):
            pieces = tokens[start:end]
            if not _valid_number(pieces):
                continue
            value = parse_amount(" ".join(pieces))
            if value is None:
                continue
            acc.append(value)
            walk(end, remaining - 1, acc)
            acc.pop()

    walk(0, count, [])
    return results


def greedy_split(tokens: Iterable[str]) -> list[int]:
    """Lecture gloutonne : chaque montant absorbe les groupes de trois chiffres qui suivent.
    Sûre quand chaque nombre commence par un groupe de moins de trois chiffres ou par un signe ;
    sinon, préférer `candidate_splits` avec un indice extérieur."""
    values: list[int] = []
    current: list[str] = []
    for token in tokens:
        if current and _valid_number(current + [token]):
            current.append(token)
            continue
        if current:
            parsed = parse_amount(" ".join(current))
            if parsed is not None:
                values.append(parsed)
        current = [token]
    if current:
        parsed = parse_amount(" ".join(current))
        if parsed is not None:
            values.append(parsed)
    return values


def format_dt(value: int) -> str:
    """Affichage tunisien d'un montant en dinars : « 1 396 203 653 DT »."""
    sign = "-" if value < 0 else ""
    return f"{sign}{abs(value):,}".replace(",", "\u202f") + " DT"
