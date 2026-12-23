import pytest

from ledgerlens.application.evaluation.reference import parse_report_line, parse_report_text, report_to_reference
from ledgerlens.domain.guardrails import (
    answer_gives_advice,
    detect_language,
    is_investment_advice_request,
    refusal,
    ungrounded_numbers,
)
from ledgerlens.domain.ratios import Input, compute

DATA = {
    ("resultat_net", 2024): 30,
    ("resultat_net", 2023): -10,
    ("revenus", 2024): 200,
    ("revenus", 2023): 160,
    ("capitaux_propres", 2024): 150,
    ("total_passifs", 2024): 300,
    ("pnb", 2024): 400,
    ("frais_personnel", 2024): -120,
    ("charges_generales", 2024): -50,
    ("dotations_amortissements_immobilisations", 2024): -10,
}


def get(item, year):
    value = DATA.get((item, year))
    return Input(item, year, value) if value is not None else None


@pytest.mark.parametrize(
    "key, sector, expected",
    [
        ("marge_nette", "corporate", 0.15),
        ("rentabilite_capitaux_propres", "corporate", 0.2),
        ("endettement", "corporate", 2.0),
        ("croissance_revenus", "corporate", 0.25),
        ("croissance_resultat_net", "corporate", 4.0),  # de -10 à 30 : hausse de 40, rapportée à |-10|
        ("coefficient_exploitation", "bank", 0.45),
    ],
)
def test_ratios(key, sector, expected):
    result = compute(key, 2024, get, sector=sector, basis="individual")
    assert result.error is None
    assert result.value == pytest.approx(expected)


def test_ratio_reports_missing_data_instead_of_guessing():
    result = compute("marge_nette", 2022, get, sector="corporate", basis="individual")
    assert result.value is None and "manquante" in result.error


def test_ratio_not_relevant_for_a_bank():
    assert compute("marge_nette", 2024, get, sector="bank", basis="individual").error


def test_consolidated_ratios_prefer_group_share():
    data = {("resultat_net", 2024): 100, ("resultat_net_groupe", 2024): 80, ("revenus", 2024): 400}
    result = compute(
        "marge_nette",
        2024,
        lambda i, y: Input(i, y, data[(i, y)]) if (i, y) in data else None,
        sector="corporate",
        basis="consolidated",
    )
    assert result.value == pytest.approx(0.2)


@pytest.mark.parametrize(
    "question",
    [
        "Est-ce que je dois acheter des actions SFBT ?",
        "Faut-il vendre BIAT maintenant ?",
        "Quelle est la meilleure action à acheter en 2027 ?",
        "Should I buy Poulina?",
        "nechri wala le fi SFBT ?",
        "نشري أسهم البنك ولا لا؟",
    ],
)
def test_advice_requests_are_detected(question):
    assert is_investment_advice_request(question)


@pytest.mark.parametrize(
    "question",
    [
        "Quel est le résultat net de la SFBT en 2024 ?",
        "Compare la marge nette de la SFBT et de Délice en 2024",
        "9adeh el marge nette mta3 SFBT fi 2024 ?",
        "Pourquoi le PNB de la BT a-t-il augmenté au 3ème trimestre ?",
    ],
)
def test_factual_questions_are_not_refused(question):
    assert not is_investment_advice_request(question)


def test_refusal_follows_the_language_of_the_question():
    assert detect_language("نشري ولا لا؟") == "ar"
    assert detect_language("9adeh el marge mta3 SFBT ?") == "derja"
    assert detect_language("Quel est le PNB au 3ème trimestre ?") == "fr"
    assert "conseil" in refusal("Dois-je acheter ?")


def test_answer_advice_is_caught():
    assert answer_gives_advice("Au vu de ces chiffres, je vous recommande d'acheter ce titre.")
    assert not answer_gives_advice("Le résultat net progresse de 2,5 % [1].")


def test_ungrounded_numbers_flags_invented_figures_but_not_years():
    tools = ['{"valeur_formatee": "282\u202f951\u202f677 DT", "pct": "20,3 %"}']
    answer = "En 2024, le résultat atteint 282 951 677 DT, soit 20,3 % des revenus ; le PNB vaut 999 999 DT."
    assert ungrounded_numbers(answer, tools) == ["999 999"]


def test_ungrounded_numbers_compares_whole_numbers_not_substrings():
    # Cas réel : le modèle a calculé lui-même une variation fausse (0,3 % en réalité).
    tools = ['{"valeur_dt": 296441388, "precedent": 295579729, "valeur": 0.2053, "page": 2}']
    answer = "Le résultat passe de 295 579 729 DT à 296 441 388 DT, soit environ 0,5 %."
    assert ungrounded_numbers(answer, tools) == ["0,5 %"]


def test_ungrounded_numbers_accepts_columns_glued_in_page_text():
    tools = ['{"extrait": "TGT A1 665 693 193 170 Créances"}']
    assert ungrounded_numbers("La caisse vaut 665 693 KDT, contre 193 170 KDT.", tools) == []


def test_report_line_uses_the_printed_variation_to_split_amounts():
    line = parse_report_line("57 AMBIGUE 665 693 193 170 244,6%")
    assert (line.current, line.previous, line.ambiguous) == (665_693, 193_170, True)
    line = parse_report_line("55 ESSOUKNA 2 066 982 -2 501 388 -182,6%")
    assert (line.current, line.previous) == (2_066_982, -2_501_388)


def test_report_text_to_reference_values():
    from pdf_factory import REPORT_LINES

    lines = parse_report_text(REPORT_LINES)
    assert [line.name for line in lines] == ["BANQUE EXEMPLE", "SOCIETE ALPHA BOISSONS", "ESSOUKNA", "MPBS", "AMBIGUE"]
    values, unknown = report_to_reference(lines, 2025, {"ALPHA": ["Société Alpha Boissons"], "BEX": ["Banque Exemple"]})
    assert {(v.company, v.fiscal_year, v.value) for v in values} >= {
        ("ALPHA", 2024, 282_951_677),
        ("BEX", 2024, 100_000_000),
    }
    assert set(unknown) == {"ESSOUKNA", "MPBS", "AMBIGUE"}
