"""Détection de l'unité d'un état financier (dinars, milliers ou millions de dinars).

Les états tunisiens l'annoncent en tête de tableau : « (Exprimé en dinar tunisien) »,
« (En K.TND) », « en milliers de dinars », « en mDT ». Attention à la casse :
« mDT » désigne des milliers de dinars, « MDT » des millions.
"""

from __future__ import annotations

import re

from ..shared.text import strip_accents

# (motif, facteur, sensible à la casse)
_RULES: list[tuple[re.Pattern[str], int]] = [
    (re.compile(r"\ben\s+millions?\s+de\s+dinars", re.I), 1_000_000),
    (re.compile(r"\(\s*en\s+(MDT|MTND|MD)\s*\)"), 1_000_000),
    (re.compile(r"\ben\s+milliers?\s+de\s+dinars", re.I), 1_000),
    (re.compile(r"\bmilliers?\s+de\s+dinars", re.I), 1_000),
    (re.compile(r"\b(K\.?\s?TND|K\.?\s?DT|KDT|TND\s?000|DT\s?000)\b", re.I), 1_000),
    (re.compile(r"\ben\s+(mDT|mD|mTND)\b"), 1_000),
    (re.compile(r"\b1\s?000\s+(dinars|DT|TND)\b", re.I), 1_000),
    (re.compile(r"\b(exprim\w*|montants?)\s+(exprim\w*\s+)?en\s+dinars?\b", re.I), 1),
    (re.compile(r"\ben\s+dinars?(\s+tunisiens?)?\b", re.I), 1),
    (re.compile(r"\bdinar\s+tunisien\b", re.I), 1),
    (re.compile(r"\(\s*en\s+(DT|TND)\s*\)", re.I), 1),
]


def detect_scale(text: str) -> int | None:
    """Renvoie 1, 1 000 ou 1 000 000, ou None si l'unité n'est pas annoncée.

    >>> detect_scale("BILAN (Exprimé en dinar tunisien)")
    1
    >>> detect_scale("(En K.TND)")
    1000
    >>> detect_scale("Chiffres exprimés en 1 000 dinars")
    1000
    >>> detect_scale("(en mDT)")
    1000
    """
    plain = strip_accents(text)
    for pattern, factor in _RULES:
        if pattern.search(plain):
            return factor
    return None
