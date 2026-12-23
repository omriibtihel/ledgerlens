"""Correspondance entre les intitulés imprimés et un vocabulaire commun de postes.

Les sociétés commerciales et industrielles suivent le système comptable des
entreprises (bilan, état de résultat), tandis que les banques suivent les normes
comptables bancaires (produit net bancaire, codes A1, P1, PR1...). Chaque poste
normalisé a une liste de motifs, comparés à l'intitulé normalisé (sans accents,
en minuscules) par correspondance exacte : un intitulé voisin mais différent
(« total des actifs courants ») ne doit pas être pris pour un autre
(« total des actifs »).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from ..shared.text import normalize_label


@dataclass(frozen=True)
class ItemDef:
    key: str
    label: str  # libellé affiché à l'utilisateur
    statement: str  # "bilan" ou "resultat"
    patterns: tuple[str, ...]
    sectors: tuple[str, ...] = ("corporate", "bank")


ITEMS: tuple[ItemDef, ...] = (
    # Bilan
    ItemDef(
        "total_actifs",
        "Total des actifs",
        "bilan",
        (r"total (des |de l |du )?actifs?( du bilan)?", r"total (general )?(de l )?actif", r"total bilan"),
    ),
    ItemDef(
        "capitaux_propres",
        "Total des capitaux propres",
        "bilan",
        (
            r"total (des )?capitaux propres( avant (l )?affectation( du resultat)?)?",
            r"total (des )?capitaux propres et interets minoritaires",
            r"total (des )?capitaux propres de l ensemble consolide",
        ),
    ),
    ItemDef(
        "capitaux_propres_groupe",
        "Capitaux propres, part du groupe",
        "bilan",
        (
            r"(total )?(des )?capitaux propres (part du groupe|du groupe|revenant a la societe (consolidante|mere))",
            r"(total )?(des )?capitaux propres groupe",
        ),
    ),
    ItemDef("interets_minoritaires_bilan", "Intérêts minoritaires (bilan)", "bilan", (r"interets minoritaires",)),
    ItemDef("total_passifs", "Total des passifs", "bilan", (r"total (des )?passifs?",)),
    ItemDef(
        "total_cp_passifs",
        "Total des capitaux propres et des passifs",
        "bilan",
        (
            r"total (des )?capitaux propres et (des )?passifs?",
            r"total (des )?passifs? et (des )?capitaux propres",
            r"total (des )?capitaux propres interets minoritaires et (des )?passifs?",
        ),
    ),
    ItemDef("capital_social", "Capital social", "bilan", (r"capital( social)?",)),
    ItemDef(
        "creances_clientele",
        "Créances sur la clientèle",
        "bilan",
        (r"creances sur (la )?clientele",),
        ("bank",),
    ),
    ItemDef(
        "depots_clientele",
        "Dépôts et avoirs de la clientèle",
        "bilan",
        (r"depots et avoirs de (la )?clientele",),
        ("bank",),
    ),
    # État de résultat
    ItemDef(
        "revenus",
        "Revenus",
        "resultat",
        (r"revenus", r"chiffre d affaires( net)?", r"ventes( nettes)?"),
        ("corporate",),
    ),
    ItemDef(
        "total_produits_exploitation",
        "Total des produits d'exploitation",
        "resultat",
        (r"total (des )?produits d exploitation",),
        ("corporate",),
    ),
    ItemDef("resultat_exploitation", "Résultat d'exploitation", "resultat", (r"resultat d exploitation",)),
    ItemDef(
        "resultat_net",
        "Résultat net de l'exercice",
        "resultat",
        (
            r"resultat net( de l exercice| de la periode| de l ensemble consolide)?",
            r"resultat (net )?de l exercice",
            r"benefice net( de l exercice)?",
        ),
    ),
    ItemDef(
        "resultat_net_groupe",
        "Résultat net, part du groupe",
        "resultat",
        (
            r"resultat net (revenant a la societe (consolidante|mere)|part du groupe|du groupe)",
            r"resultat net (de l exercice )?part du groupe",
            r"part du groupe",
        ),
    ),
    ItemDef(
        "resultat_apres_modifications",
        "Résultat après modifications comptables",
        "resultat",
        (r"resultat (net )?apres modifications? comptables?",),
    ),
    ItemDef("pnb", "Produit net bancaire", "resultat", (r"produit net bancaire",), ("bank",)),
    ItemDef("frais_personnel", "Frais de personnel", "resultat", (r"frais de personnel",), ("bank",)),
    ItemDef(
        "charges_generales",
        "Charges générales d'exploitation",
        "resultat",
        (r"charges generales d exploitation",),
        ("bank",),
    ),
    ItemDef(
        "dotations_amortissements_immobilisations",
        "Dotations aux amortissements sur immobilisations",
        "resultat",
        (r"dotations? aux amortissements( et aux provisions)? sur immobilisations",),
        ("bank",),
    ),
)

ITEMS_BY_KEY = {item.key: item for item in ITEMS}
_COMPILED = [(item, [re.compile(rf"^{p}$") for p in item.patterns]) for item in ITEMS]


def match_item(label: str, statement: str, sector: str) -> ItemDef | None:
    """Poste normalisé correspondant à un intitulé, ou None.

    >>> match_item("TOTAL DES ACTIFS", "bilan", "corporate").key
    'total_actifs'
    >>> match_item("Total des actifs courants", "bilan", "corporate") is None
    True
    >>> match_item("Résultat net revenant à la société consolidante", "resultat", "corporate").key
    'resultat_net_groupe'
    """
    norm = normalize_label(label)
    if not norm:
        return None
    for item, patterns in _COMPILED:
        if item.statement != statement or sector not in item.sectors:
            continue
        if any(p.match(norm) for p in patterns):
            return item
    return None
