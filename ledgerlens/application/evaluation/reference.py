"""Valeurs de référence publiées par la Bourse de Tunis, pour évaluer l'extraction.

La BVMT publie chaque année une note « Évolution des résultats annuels des
sociétés cotées » : une ligne par société, avec le résultat de l'exercice, celui
de l'exercice précédent et la variation en pourcentage. Ces lignes servent de
vérité de référence.

Difficulté : dans le texte de la note, « 665 693 193 170 244,6% » peut se couper
de plusieurs façons. La variation imprimée tranche : on garde la coupe dont la
variation calculée lui correspond.
"""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from pathlib import Path

from rapidfuzz import fuzz, process

from ...extraction.amounts import candidate_splits
from ...shared.text import normalize_spaces

_LINE = re.compile(
    r"^\s*(?P<rank>\d{1,3})\s+(?P<name>.+?)\s+(?P<numbers>[(\-\u2212]?\d{1,3}(?:[\s\u00a0\u202f]+[(\-\u2212]?\d{1,3}\)?)+)"
    r"\s+(?P<pct>[-\u2212]?\s?\d[\d\s]*(?:[.,]\d+)?)\s*%\s*$"
)


@dataclass
class ReferenceValue:
    company: str
    fiscal_year: int
    item: str
    value: int  # en dinars
    basis: str | None = None
    source: str = ""


@dataclass
class ReportLine:
    rank: int
    name: str
    current: int
    previous: int
    variation_pct: float
    ambiguous: bool  # plusieurs coupes possibles, tranchées par la variation


def _variation(current: int, previous: int) -> float | None:
    if previous == 0:
        return None
    return (current - previous) / previous * 100


def parse_report_line(line: str) -> ReportLine | None:
    """Lit une ligne de la note BVMT : rang, société, montant N, montant N-1, variation.

    >>> r = parse_report_line("57 AMBIGUE 665 693 193 170 244,6%")
    >>> (r.current, r.previous, r.ambiguous)
    (665693, 193170, True)
    """
    m = _LINE.match(normalize_spaces(line))
    if not m:
        return None
    pct = float(m.group("pct").replace("\u2212", "-").replace(" ", "").replace(",", "."))
    tokens = m.group("numbers").split()
    options = candidate_splits(tokens, 2)
    if not options:
        return None
    best, best_gap = None, float("inf")
    for current, previous in options:
        computed = _variation(current, previous)
        if computed is None:
            continue
        # La BVMT calcule (N - N-1) / N-1 ; on accepte aussi la convention en valeur absolue.
        gap = min(abs(computed - pct), abs((current - previous) / abs(previous) * 100 - pct))
        if gap < best_gap:
            best, best_gap = (current, previous), gap
    if best is None or best_gap > 0.6:
        return None
    return ReportLine(int(m.group("rank")), m.group("name").strip(), best[0], best[1], pct, len(options) > 1)


def parse_report_text(text: str) -> list[ReportLine]:
    return [line for raw in text.splitlines() if (line := parse_report_line(raw))]


def report_to_reference(
    lines: list[ReportLine], year: int, companies: dict[str, list[str]], *, item: str = "resultat_net", source: str = ""
) -> tuple[list[ReferenceValue], list[str]]:
    """Associe les noms de la note aux codes des sociétés (nom et alias), par rapprochement flou.

    `companies` : code -> [nom, alias...]. Renvoie les valeurs et les noms non reconnus."""
    choices = {alias.upper(): code for code, names in companies.items() for alias in [code, *names] if alias}
    values: list[ReferenceValue] = []
    unknown: list[str] = []
    for line in lines:
        match = process.extractOne(line.name.upper(), list(choices), scorer=fuzz.WRatio, score_cutoff=88)
        if not match:
            unknown.append(line.name)
            continue
        code = choices[match[0]]
        values.append(ReferenceValue(code, year, item, line.current, None, source))
        values.append(ReferenceValue(code, year - 1, item, line.previous, None, source))
    return values, unknown


def load_reference_csv(path: str | Path) -> list[ReferenceValue]:
    """Lit `eval/reference.csv` (colonnes : societe, exercice, indicateur, valeur_dt, base, source)."""
    values: list[ReferenceValue] = []
    with open(path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            raw = row["valeur_dt"].replace(" ", "").replace("\u00a0", "").replace("\u202f", "")
            values.append(
                ReferenceValue(
                    company=row["societe"].strip().upper(),
                    fiscal_year=int(row["exercice"]),
                    item=row["indicateur"].strip(),
                    value=int(raw),
                    basis=(row.get("base") or "").strip() or None,
                    source=(row.get("source") or "").strip(),
                )
            )
    return values


def write_reference_csv(path: str | Path, values: list[ReferenceValue]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["societe", "exercice", "indicateur", "valeur_dt", "base", "source"])
        for v in values:
            writer.writerow([v.company, v.fiscal_year, v.item, v.value, v.basis or "", v.source])
