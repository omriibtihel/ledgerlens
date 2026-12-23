import pytest

from ledgerlens.extraction.checks import run_checks
from ledgerlens.extraction.pipeline import ExtractedFigure, extract_pdf

EXPECTED_ALPHA_2024 = {
    "total_actifs": 2_122_262_765,
    "capitaux_propres": 1_419_478_330,
    "capitaux_propres_groupe": 1_336_214_867,
    "total_passifs": 702_784_435,
    "total_cp_passifs": 2_122_262_765,
    "revenus": 1_396_203_653,
    "resultat_exploitation": 340_662_832,
    "resultat_net": 296_441_388,
    "resultat_net_groupe": 282_951_677,
}

EXPECTED_BEX_2024 = {
    "total_actifs": 9_387_000_000,
    "creances_clientele": 6_120_450_000,
    "depots_clientele": 7_450_000_000,
    "total_passifs": 8_277_000_000,
    "capitaux_propres": 1_110_000_000,
    "pnb": 438_800_000,
    "resultat_net": 100_000_000,
    "frais_personnel": -140_300_000,
}


def values(result, year):
    return {f.item: f.value for f in result.figures if f.fiscal_year == year}


def test_corporate_consolidated_statements(corporate):
    result = extract_pdf(corporate, ocr=False)
    assert (result.sector, result.basis, result.fiscal_year, result.scale) == ("corporate", "consolidated", 2024, 1)
    got = values(result, 2024)
    assert {k: got.get(k) for k in EXPECTED_ALPHA_2024} == EXPECTED_ALPHA_2024
    assert values(result, 2023)["revenus"] == 1_369_328_653
    assert result.warnings == []


def test_notes_tables_do_not_override_statements(corporate):
    result = extract_pdf(corporate, ocr=False)
    revenus = result.get("revenus", 2024)
    assert revenus.value == 1_396_203_653 and revenus.page == 2


def test_figures_keep_their_source_page_and_label(corporate):
    figure = extract_pdf(corporate, ocr=False).get("total_actifs", 2024)
    assert (figure.page, figure.label, figure.printed, figure.method) == (
        1,
        "TOTAL DES ACTIFS",
        "2 122 262 765",
        "text",
    )
    assert figure.is_comparative is False
    assert extract_pdf(corporate, ocr=False).get("total_actifs", 2023).is_comparative is True


def test_bank_statements_in_thousands(bank):
    result = extract_pdf(bank, ocr=False)
    assert (result.sector, result.basis, result.scale) == ("bank", "individual", 1000)
    got = values(result, 2024)
    assert {k: got.get(k) for k in EXPECTED_BEX_2024} == EXPECTED_BEX_2024
    assert values(result, 2023)["total_actifs"] == 8_499_000_000


@pytest.mark.ocr
def test_scanned_statements_are_read_by_ocr(corporate_scan):
    result = extract_pdf(corporate_scan, ocr=True)
    assert result.ocr_pages == [1, 2, 3]
    got = values(result, 2024)
    assert {k: got.get(k) for k in EXPECTED_ALPHA_2024} == EXPECTED_ALPHA_2024
    assert all(f.method == "ocr" for f in result.figures)


def _figure(item, value, year=2024):
    return ExtractedFigure(item, year, str(year), value, str(value), 1, 1, item, "bilan", "text", 0.95)


def test_checks_flag_an_unbalanced_balance_sheet():
    figures = [
        _figure("total_actifs", 1_000),
        _figure("total_cp_passifs", 1_200),
        _figure("capitaux_propres", 400),
        _figure("total_passifs", 600),
    ]
    warnings = run_checks(figures)
    assert any("total des actifs" in w for w in warnings)
    assert figures[0].confidence < 0.95


def test_checks_accept_a_balanced_sheet_with_minorities():
    figures = [
        _figure("total_actifs", 1_000),
        _figure("total_cp_passifs", 1_000),
        _figure("capitaux_propres", 350),
        _figure("interets_minoritaires_bilan", 50),
        _figure("total_passifs", 600),
    ]
    assert run_checks(figures) == []


def test_missing_ocr_engine_gives_a_warning_instead_of_a_crash(corporate_scan):
    from ledgerlens.extraction import OcrUnavailable, PdfLoader, StatementExtractor

    class BrokenOcr:
        method = "ocr"
        calls = 0

        def read(self, path, page, number):
            BrokenOcr.calls += 1
            raise OcrUnavailable("TesseractNotFoundError : tesseract is not installed")

    result = StatementExtractor(PdfLoader(ocr_reader=BrokenOcr())).extract(corporate_scan)
    assert result.figures == []
    assert BrokenOcr.calls == 1  # pas de nouvel essai à chaque page
    assert any("OCR indisponible" in w and "Tesseract" in w for w in result.warnings)
