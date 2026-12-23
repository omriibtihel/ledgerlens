"""Reconnaissance du type de page (bilan, état de résultat...) et du type de document."""

from __future__ import annotations

import re

from ..shared.text import normalize_query

_BILAN = re.compile(r"\bbilan(s)?\b(?! *hors)")
_HORS_BILAN = re.compile(r"\b(etat des )?engagements hors bilan\b")
_RESULTAT = re.compile(r"\betat(s)? de(s)? resultats?\b|\betat du resultat\b|\bcompte de resultat\b")
_FLUX = re.compile(r"\betat(s)? de(s)? flux de tresorerie\b|\btableau des flux\b")
_NOTES = re.compile(r"\bnotes aux etats financiers\b")


def classify_page(text: str) -> str | None:
    """« bilan », « resultat », « flux », « hors_bilan », « notes » ou None.

    Seul le début de la page compte : le titre d'un état y figure, alors que
    les notes citent souvent le bilan plus bas."""
    head = normalize_query(text)[:400]
    if _RESULTAT.search(head):
        return "resultat"
    if _FLUX.search(head):
        return "flux"
    if _HORS_BILAN.search(head) and not _BILAN.search(_HORS_BILAN.sub(" ", head)):
        return "hors_bilan"
    if _BILAN.search(head):
        return "bilan"
    if _NOTES.search(head):
        return "notes"
    return None


def detect_basis(first_pages_text: str) -> str:
    """« consolidated » si le document présente des états consolidés, sinon « individual »."""
    head = normalize_query(first_pages_text)[:3000]
    return "consolidated" if re.search(r"\bconsolide(e|s|es)?\b", head) else "individual"


def detect_sector(all_text: str) -> str:
    """« bank » pour les états au format bancaire, « insurance » pour les assurances,
    sinon « corporate »."""
    norm = normalize_query(all_text)
    if "produit net bancaire" in norm:
        return "bank"
    if re.search(r"\bprimes (emises|acquises)\b", norm) and "provisions techniques" in norm:
        return "insurance"
    return "corporate"
