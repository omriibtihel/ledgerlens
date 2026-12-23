import pytest

from ledgerlens.extraction.amounts import candidate_splits, format_dt, greedy_split, parse_amount
from ledgerlens.extraction.units import detect_scale


@pytest.mark.parametrize(
    "text, expected",
    [
        ("1 396 203 653", 1_396_203_653),
        ("(97 425)", -97_425),
        ("-20 975 359", -20_975_359),
        ("\u2212 1 200", -1_200),
        ("1\u00a0234\u202f567", 1_234_567),
        ("1.234.567", 1_234_567),
        ("-", 0),
        ("0", 0),
    ],
)
def test_parse_amount_reads_tunisian_formats(text, expected):
    assert parse_amount(text) == expected


@pytest.mark.parametrize("text", ["", "3.19", "A1", "12 34", "1 2345", "abc"])
def test_parse_amount_rejects_non_amounts(text):
    assert parse_amount(text) is None


def test_candidate_splits_lists_every_valid_reading():
    assert candidate_splits(["665", "693", "193", "170"], 2) == [
        [665, 693_193_170],
        [665_693, 193_170],
        [665_693_193, 170],
    ]


def test_candidate_splits_respects_signs_and_parentheses():
    assert candidate_splits(["2", "066", "982", "-2", "501", "388"], 2) == [[2_066_982, -2_501_388]]
    assert candidate_splits(["(97", "425)", "(97", "750)"], 2) == [[-97_425, -97_750]]


def test_greedy_split_is_safe_when_groups_start_short():
    assert greedy_split(["44", "047", "290", "44", "047", "290"]) == [44_047_290, 44_047_290]


def test_format_dt_uses_narrow_spaces():
    assert format_dt(-1_234_567) == "-1\u202f234\u202f567 DT"


@pytest.mark.parametrize(
    "text, scale",
    [
        ("BILAN (Exprimé en dinar tunisien)", 1),
        ("(Exprimés en dinars)", 1),
        ("(En K.TND)", 1_000),
        ("Montants en milliers de dinars", 1_000),
        ("(en mDT)", 1_000),
        ("Chiffres exprimés en 1 000 dinars", 1_000),
        ("(en MDT)", 1_000_000),
        ("ETATS FINANCIERS", None),
    ],
)
def test_detect_scale(text, scale):
    assert detect_scale(text) == scale
