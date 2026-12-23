"""Ratios financiers calculés par du code, jamais par le modèle de langage.

Chaque ratio déclare sa formule et les postes dont il a besoin ; le résultat
garde les valeurs utilisées et leur source, pour que la réponse puisse montrer
le calcul. Pour des états consolidés, les postes « part du groupe » sont
préférés quand ils existent, afin que numérateur et dénominateur portent sur
le même périmètre.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from .models import SourceRef


@dataclass(frozen=True)
class RatioDef:
    key: str
    label: str
    formula: str
    sectors: tuple[str, ...]
    description: str


RATIOS: dict[str, RatioDef] = {
    r.key: r
    for r in (
        RatioDef(
            "marge_nette",
            "Marge nette",
            "résultat net / revenus",
            ("corporate",),
            "Part des revenus qui reste en bénéfice après toutes les charges et l'impôt.",
        ),
        RatioDef(
            "rentabilite_capitaux_propres",
            "Rentabilité des capitaux propres (ROE)",
            "résultat net / capitaux propres",
            ("corporate", "bank"),
            "Bénéfice dégagé pour 100 dinars de capitaux propres.",
        ),
        RatioDef(
            "endettement",
            "Ratio d'endettement",
            "total des passifs / capitaux propres",
            ("corporate",),
            "Dettes et autres passifs rapportés aux capitaux propres.",
        ),
        RatioDef(
            "croissance_revenus",
            "Croissance des revenus",
            "revenus N / revenus N-1 - 1",
            ("corporate",),
            "Évolution des revenus sur un an.",
        ),
        RatioDef(
            "croissance_resultat_net",
            "Croissance du résultat net",
            "résultat net N / résultat net N-1 - 1",
            ("corporate", "bank"),
            "Évolution du résultat net sur un an.",
        ),
        RatioDef(
            "croissance_pnb",
            "Croissance du produit net bancaire",
            "PNB N / PNB N-1 - 1",
            ("bank",),
            "Évolution du produit net bancaire sur un an.",
        ),
        RatioDef(
            "coefficient_exploitation",
            "Coefficient d'exploitation",
            "(frais de personnel + charges générales d'exploitation + dotations aux amortissements) / PNB",
            ("bank",),
            "Part du produit net bancaire absorbée par les charges de fonctionnement.",
        ),
    )
}


@dataclass(frozen=True)
class Input:
    item: str
    fiscal_year: int
    value: int
    source: SourceRef | None = None


@dataclass
class RatioResult:
    key: str
    label: str
    formula: str
    value: float | None
    inputs: list[Input]
    error: str | None = None

    def as_percent(self) -> str | None:
        if self.value is None:
            return None
        return f"{self.value * 100:.1f} %".replace(".", ",")


Getter = Callable[[str, int], Input | None]


def _first(get: Getter, items: list[str], year: int) -> Input | None:
    for item in items:
        found = get(item, year)
        if found is not None:
            return found
    return None


def compute(key: str, year: int, get: Getter, *, sector: str, basis: str) -> RatioResult:
    """Calcule un ratio. `get(item, year)` renvoie un `Input` ou None."""
    if key not in RATIOS:
        raise KeyError(key)
    ratio = RATIOS[key]
    if sector not in ratio.sectors:
        return RatioResult(
            key, ratio.label, ratio.formula, None, [], f"ratio non pertinent pour le format « {sector} »"
        )
    net = ["resultat_net_groupe", "resultat_net"] if basis == "consolidated" else ["resultat_net"]
    equity = ["capitaux_propres_groupe", "capitaux_propres"] if basis == "consolidated" else ["capitaux_propres"]

    def missing(*names: str) -> RatioResult:
        return RatioResult(
            key, ratio.label, ratio.formula, None, [], "donnée manquante : " + ", ".join(names) + f" ({year})"
        )

    if key in ("marge_nette", "rentabilite_capitaux_propres", "endettement"):
        num_items, den_items = {
            "marge_nette": (net, ["revenus"]),
            "rentabilite_capitaux_propres": (net, equity),
            "endettement": (["total_passifs"], equity),
        }[key]
        num, den = _first(get, num_items, year), _first(get, den_items, year)
        if num is None or den is None:
            return missing(*(num_items[-1:] if num is None else []), *(den_items[-1:] if den is None else []))
        if den.value == 0:
            return RatioResult(key, ratio.label, ratio.formula, None, [num, den], "division par zéro")
        return RatioResult(key, ratio.label, ratio.formula, num.value / den.value, [num, den])

    if key.startswith("croissance_"):
        items = {"croissance_revenus": ["revenus"], "croissance_resultat_net": net, "croissance_pnb": ["pnb"]}[key]
        cur, prev = _first(get, items, year), _first(get, items, year - 1)
        if cur is None or prev is None:
            return missing(items[-1])
        if prev.value == 0:
            return RatioResult(key, ratio.label, ratio.formula, None, [cur, prev], "division par zéro")
        # Variation rapportée à la valeur absolue : un passage de -10 à +5 est une hausse.
        return RatioResult(key, ratio.label, ratio.formula, (cur.value - prev.value) / abs(prev.value), [cur, prev])

    if key == "coefficient_exploitation":
        parts = [
            get(i, year) for i in ("frais_personnel", "charges_generales", "dotations_amortissements_immobilisations")
        ]
        pnb = get("pnb", year)
        if pnb is None or any(p is None for p in parts[:2]):
            return missing("pnb" if pnb is None else "charges d'exploitation")
        charges = sum(abs(p.value) for p in parts if p is not None)
        inputs = [p for p in parts if p is not None] + [pnb]
        return RatioResult(key, ratio.label, ratio.formula, charges / pnb.value if pnb.value else None, inputs)

    raise KeyError(key)  # pragma: no cover
