"""Petites fonctions de normalisation du texte, partagées par tout le projet."""

from __future__ import annotations

import re
import unicodedata

_SPACES = re.compile(r"[\u00a0\u202f\u2009\u2007\t]+")
_MULTI_SPACE = re.compile(r"\s+")
_APOSTROPHES = re.compile(r"[\u2019\u2018\u02bc`´]")
_NON_WORD = re.compile(r"[^a-z0-9 ]+")


def normalize_spaces(text: str) -> str:
    """Remplace les espaces insécables (fréquents dans les PDF) par des espaces simples."""
    return _MULTI_SPACE.sub(" ", _SPACES.sub(" ", text)).strip()


def strip_accents(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def normalize_label(label: str) -> str:
    """Forme canonique d'un intitulé de poste comptable, pour comparer sans se soucier
    des accents, de la casse, de la ponctuation ni des numérotations en tête de ligne.

    >>> normalize_label("Total des Capitaux propres et des Passifs")
    'total des capitaux propres et des passifs'
    >>> normalize_label("II - Résultat d’exploitation")
    'resultat d exploitation'
    """
    text = _APOSTROPHES.sub("'", normalize_spaces(label))
    text = strip_accents(text).lower()
    text = _NON_WORD.sub(" ", text)
    text = _MULTI_SPACE.sub(" ", text).strip()
    # Numérotations de tête : « i », « ii », « a », « 1 », « b 2 »...
    text = re.sub(r"^((?:[ivx]{1,4}|[a-h]|\d{1,2})\s+)+(?=[a-z]{3})", "", text)
    return text


def normalize_query(text: str) -> str:
    """Normalisation légère pour la recherche et la détection d'intention :
    minuscules, sans accents, espaces simples (les chiffres et l'arabe sont conservés)."""
    text = _APOSTROPHES.sub("'", normalize_spaces(text))
    return strip_accents(text).lower()
