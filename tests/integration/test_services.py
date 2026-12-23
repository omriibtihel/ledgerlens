import pytest

from ledgerlens.application.evaluation.extraction import evaluate_extraction
from ledgerlens.application.evaluation.reference import ReferenceValue
from ledgerlens.domain.errors import DataNotFound, UnknownCompany, UnknownMetric


def test_ingestion_is_idempotent(container, corporate):
    container.ingestion.ingest_file(corporate, "ALPHA")
    with container.uow_factory() as uow:
        docs = uow.documents.for_company("ALPHA")
        assert len(docs) == 1
        assert len(uow.figures.find("ALPHA", "revenus", 2024)) == 1


def test_company_resolution_tolerates_names_and_typos(container):
    assert container.finance.resolve("alpha boissons").code == "ALPHA"
    assert container.finance.resolve("Banque Exemple").code == "BEX"
    assert container.finance.resolve("Banqe Exemple").code == "BEX"
    with pytest.raises(UnknownCompany):
        container.finance.resolve("Tunisair")


def test_figure_comes_with_its_source(container):
    f = container.finance.figure("ALPHA", 2024, "revenus")
    assert f.value == 1_396_203_653 and f.basis == "consolidated"
    assert (f.source.document, f.source.page, f.source.url) == (
        "alpha-etats-financiers-consolides-2024.pdf",
        2,
        "https://example.org/alpha-2024.pdf",
    )


def test_previous_year_is_served_from_comparative_column(container):
    f = container.finance.figure("BEX", 2023, "pnb")
    assert f.value == 404_600_000 and f.source.is_comparative


def test_consolidated_net_result_falls_back_to_group_share_when_asked_for_net_result(container):
    assert container.finance.figure("ALPHA", 2024, "resultat_net").value == 296_441_388


def test_errors_are_explicit(container):
    with pytest.raises(DataNotFound):
        container.finance.figure("ALPHA", 2019, "revenus")
    with pytest.raises(UnknownMetric):
        container.finance.figure("ALPHA", 2024, "ebitda")


def test_ratios_through_the_service(container):
    marge = container.finance.ratio("ALPHA", 2024, "marge_nette").result
    assert marge.as_percent() == "20,3 %"
    assert [i.item for i in marge.inputs] == ["resultat_net_groupe", "revenus"]
    coef = container.finance.ratio("BEX", 2024, "coefficient_exploitation").result
    assert coef.value == pytest.approx(208_300 / 438_800)


def test_compare_mixes_valid_rows_and_errors(container):
    rows = container.finance.compare(["ALPHA", "BEX", "Inconnue"], 2024, "rentabilite_capitaux_propres")
    assert [r.company_code for r in rows[:2]] == ["ALPHA", "BEX"]
    assert rows[1].value == pytest.approx(100 / 1110)
    assert rows[2].error


def test_document_search_finds_the_note(container):
    hits = container.documents.search("pourquoi les revenus ont augmenté volumes", "ALPHA")
    assert hits and hits[0].page == 3


def test_extraction_evaluation_against_reference(container):
    refs = [
        ReferenceValue("ALPHA", 2024, "revenus", 1_396_203_653, "consolidated"),
        ReferenceValue("BEX", 2024, "resultat_net", 100_000_000),
        ReferenceValue("BEX", 2023, "resultat_net", 90_000_400),  # dans l'arrondi des milliers
        ReferenceValue("BEX", 2024, "pnb", 438_900_000),  # écart volontaire
        ReferenceValue("ALPHA", 2025, "revenus", 1),
    ]  # exercice non ingéré
    lines = evaluate_extraction(container.uow_factory, refs)
    assert [line.status for line in lines] == ["juste", "juste", "juste", "écart", "absent"]
