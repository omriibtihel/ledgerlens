"""Contrôles comptables : un bilan doit être équilibré.

Ces identités ne dépendent pas de la société ; elles détectent une colonne mal
lue, un chiffre coupé ou une unité erronée. Un contrôle qui échoue abaisse la
confiance des chiffres concernés et produit un avertissement.
"""

from __future__ import annotations

from collections import defaultdict
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover
    from .pipeline import ExtractedFigure

PENALTY = 0.4


def _close(a: int, b: int, scale: int) -> bool:
    # Tolérance : une unité d'arrondi par terme additionné.
    return abs(a - b) <= 2 * scale


def run_checks(figures: list[ExtractedFigure]) -> list[str]:
    by_year: dict[int, dict[str, ExtractedFigure]] = defaultdict(dict)
    for f in figures:
        by_year[f.fiscal_year].setdefault(f.item, f)

    warnings: list[str] = []
    for year, items in sorted(by_year.items()):
        actifs = items.get("total_actifs")
        total = items.get("total_cp_passifs")
        cp = items.get("capitaux_propres")
        passifs = items.get("total_passifs")
        minor = items.get("interets_minoritaires_bilan")

        if actifs and total:
            if not _close(actifs.value, total.value, actifs.scale):
                warnings.append(
                    f"{year} : total des actifs ({actifs.value:,}) différent du total "
                    f"capitaux propres et passifs ({total.value:,})"
                )
                for f in (actifs, total):
                    f.confidence = max(0.0, f.confidence - PENALTY)
            else:
                for f in (actifs, total):
                    f.confidence = min(1.0, f.confidence + 0.05)
        if cp and passifs and (total or actifs):
            reference = total or actifs
            expected = cp.value + passifs.value
            with_minorities = expected + (minor.value if minor else 0)
            if not (_close(expected, reference.value, cp.scale) or _close(with_minorities, reference.value, cp.scale)):
                warnings.append(
                    f"{year} : capitaux propres + passifs ({expected:,}) différent du total ({reference.value:,})"
                )
                for f in (cp, passifs):
                    f.confidence = max(0.0, f.confidence - PENALTY)
    return warnings
