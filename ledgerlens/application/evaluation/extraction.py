"""Évaluation de l'extraction contre les valeurs de référence de la BVMT.

Un chiffre est juste si l'écart avec la référence ne dépasse pas l'arrondi de
l'unité du document : un état publié en milliers de dinars ne peut pas être plus
précis qu'à 500 dinars près.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from ...domain.models import FigureRecord
from ..ports import UnitOfWorkFactory
from .reference import ReferenceValue

# Postes voisins, consultés pour expliquer un écart ; jamais comptés comme justes.
ALTERNATIVES = {
    "resultat_net": ["resultat_net_groupe", "resultat_apres_modifications"],
    "revenus": ["total_produits_exploitation"],
}


@dataclass
class EvalLine:
    company: str
    fiscal_year: int
    item: str
    expected: int
    found: int | None
    basis: str | None
    method: str | None
    page: int | None
    status: str  # « juste », « écart » ou « absent »
    note: str = ""


def _ok(record: FigureRecord, expected: int) -> bool:
    return abs(record.value - expected) <= max(1, record.scale // 2)


def _order(record: FigureRecord) -> tuple:
    # Document de l'exercice même avant les comparatifs ; états individuels (base usuelle des
    # synthèses de la BVMT) avant les consolidés.
    return (record.is_comparative, record.document.basis != "individual", -record.confidence)


def _alternative(uow, ref: ReferenceValue) -> str:
    """Poste voisin qui porte la valeur attendue : oriente la correction (taxonomie ou référence)."""
    for alt in ALTERNATIVES.get(ref.item, []):
        for record in uow.figures.find(ref.company, alt, ref.fiscal_year, ref.basis):
            if _ok(record, ref.value):
                return f"valeur trouvée sous « {alt} » ({record.document.basis}, p.{record.page})"
    return ""


def _line(ref: ReferenceValue, record: FigureRecord | None, status: str, note: str = "") -> EvalLine:
    return EvalLine(
        company=ref.company,
        fiscal_year=ref.fiscal_year,
        item=ref.item,
        expected=ref.value,
        found=record.value if record else None,
        basis=record.document.basis if record else ref.basis,
        method=record.method if record else None,
        page=record.page if record else None,
        status=status,
        note=note,
    )


def evaluate_extraction(uow_factory: UnitOfWorkFactory, references: list[ReferenceValue]) -> list[EvalLine]:
    lines: list[EvalLine] = []
    with uow_factory() as uow:
        for ref in references:
            if uow.companies.get(ref.company) is None:
                lines.append(_line(ref, None, "absent", "société inconnue"))
                continue
            records = sorted(uow.figures.find(ref.company, ref.item, ref.fiscal_year, ref.basis), key=_order)
            if not records:
                lines.append(_line(ref, None, "absent", _alternative(uow, ref)))
                continue
            best = records[0]
            if _ok(best, ref.value):
                lines.append(_line(ref, best, "juste"))
                continue
            other = next((r for r in records[1:] if _ok(r, ref.value)), None)
            note = (
                f"valeur juste dans un autre document ({other.document.basis}, {other.document.fiscal_year})"
                if other
                else _alternative(uow, ref)
            )
            lines.append(_line(ref, best, "écart", note))
    return lines


def _fmt(value: int) -> str:
    return f"{value:,}".replace(",", " ")


def _pct(part: int, total: int) -> str:
    return f"{part / total:.1%}".replace(".", ",").replace("%", " %")


def summarize(lines: list[EvalLine]) -> str:
    if not lines:
        return "Aucune référence."
    counts = Counter(line.status for line in lines)
    by_method: dict[str, Counter] = {}
    for line in lines:
        if line.method:
            by_method.setdefault(line.method, Counter())[line.status] += 1
    out = [
        f"Exactitude de l'extraction : {counts['juste']}/{len(lines)} = {_pct(counts['juste'], len(lines))}",
        f"  justes : {counts['juste']} | écarts : {counts['écart']} | absents : {counts['absent']}",
    ]
    out += [f"  lecture {m} : {c['juste']}/{sum(c.values())} justes" for m, c in sorted(by_method.items())]
    for line in lines:
        if line.status != "juste":
            found = _fmt(line.found) if line.found is not None else "-"
            where = f" (p.{line.page}, {line.method})" if line.page else ""
            note = f" - {line.note}" if line.note else ""
            out.append(
                f"  [{line.status}] {line.company} {line.fiscal_year} {line.item} : "
                f"attendu {_fmt(line.expected)}, lu {found}{where}{note}"
            )
    return "\n".join(out)
