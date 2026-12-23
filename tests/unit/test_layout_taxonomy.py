import pytest

from ledgerlens.domain.taxonomy import match_item
from ledgerlens.extraction.layout import Line, Row, find_columns, merge_wrapped_labels, parse_period, parse_row
from ledgerlens.extraction.readers import Word


def words(*items: tuple[str, float]) -> Line:
    """Ligne de mots de 30 points de large, centrés sur les abscisses données."""
    return Line([Word(text, x - 15, x + 15, 100, 110) for text, x in items])


@pytest.mark.parametrize(
    "token, expected",
    [
        ("31.12.2024", (2024, "2024-12-31")),
        ("31/12/2023", (2023, "2023-12-31")),
        ("30.06.2025", (2025, "2025-06-30")),
        ("déc.-24", (2024, "2024-12")),
        ("Déc-23", (2023, "2023-12")),
        ("2025", (2025, "2025")),
        ("15", None),
        ("3.19", None),
    ],
)
def test_parse_period(token, expected):
    assert parse_period(token) == expected


def test_find_columns_on_a_header_line():
    columns = find_columns(words(("Notes", 330), ("31.12.2024", 440), ("31.12.2023", 530)))
    assert [(c.year, round(c.x)) for c in columns] == [(2024, 440), (2023, 530)]


def test_find_columns_ignores_a_data_row_with_distant_years():
    assert find_columns(words(("Effectif", 50), ("2015", 440), ("2010", 530))) is None


def test_parse_row_uses_positions_to_split_ambiguous_amounts():
    columns = find_columns(words(("Note", 330), ("déc.-24", 440), ("déc.-23", 530)))
    row = parse_row(words(("Caisse", 60), ("A1", 330), ("665", 425), ("693", 445), ("193", 515), ("170", 535)), columns)
    assert row.note == "A1"
    assert row.values == {"2024-12": 665_693, "2023-12": 193_170}


def test_parse_row_recovers_a_note_placed_inside_the_first_column():
    columns = find_columns(words(("31.12.2024", 440), ("31.12.2023", 530)))
    row = parse_row(
        words(
            ("Revenus", 60),
            ("15", 405),
            ("1", 420),
            ("396", 432),
            ("203", 444),
            ("653", 456),
            ("1", 510),
            ("369", 522),
            ("328", 534),
            ("653", 546),
        ),
        columns,
    )
    assert row.note == "15"
    assert row.values == {"2024-12-31": 1_396_203_653, "2023-12-31": 1_369_328_653}


def test_merge_wrapped_labels_joins_a_label_split_over_two_lines():
    rows = [
        Row("ACTIF", None, {}),
        Row("Caisse et avoirs auprès de la BCT, CCP et", None, {}),
        Row("TGT", "A1", {"2024": 1}),
    ]
    merged = merge_wrapped_labels(rows)
    assert [r.label for r in merged] == ["ACTIF", "Caisse et avoirs auprès de la BCT, CCP et TGT"]


@pytest.mark.parametrize(
    "label, statement, sector, key",
    [
        ("TOTAL DES ACTIFS", "bilan", "corporate", "total_actifs"),
        ("Total des actifs courants", "bilan", "corporate", None),
        ("TOTAL DES CAPITAUX PROPRES ET DES PASSIFS", "bilan", "corporate", "total_cp_passifs"),
        ("Total des capitaux propres avant affectation", "bilan", "corporate", "capitaux_propres"),
        ("Capitaux propres part du groupe", "bilan", "corporate", "capitaux_propres_groupe"),
        ("Revenus", "resultat", "corporate", "revenus"),
        ("Chiffre d’affaires", "resultat", "corporate", "revenus"),
        ("Résultat net de l'exercice", "resultat", "corporate", "resultat_net"),
        ("Résultat net revenant à la société consolidante", "resultat", "corporate", "resultat_net_groupe"),
        ("PRODUIT NET BANCAIRE", "resultat", "bank", "pnb"),
        ("Produit net bancaire", "resultat", "corporate", None),
        ("Dépôts et avoirs de la clientèle", "bilan", "bank", "depots_clientele"),
    ],
)
def test_match_item(label, statement, sector, key):
    item = match_item(label, statement, sector)
    assert (item.key if item else None) == key
