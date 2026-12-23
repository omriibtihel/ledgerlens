"""Fixtures partagées : PDF de test générés une fois par session, conteneur sur base en mémoire."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent / "integration"))

from pdf_factory import bank_pdf, corporate_pdf, scanned_copy  # noqa: E402

from ledgerlens.bootstrap import build_container  # noqa: E402
from ledgerlens.config import Settings  # noqa: E402

HAS_TESSERACT = shutil.which("tesseract") is not None and shutil.which("pdftoppm") is not None


@pytest.fixture(scope="session")
def pdf_dir(tmp_path_factory) -> Path:
    return tmp_path_factory.mktemp("pdfs")


@pytest.fixture(scope="session")
def corporate(pdf_dir) -> Path:
    return corporate_pdf(pdf_dir / "alpha-etats-financiers-consolides-2024.pdf")


@pytest.fixture(scope="session")
def bank(pdf_dir) -> Path:
    return bank_pdf(pdf_dir / "bex-etats-financiers-individuels-2024.pdf")


@pytest.fixture(scope="session")
def corporate_scan(pdf_dir, corporate) -> Path:
    if not HAS_TESSERACT:
        pytest.skip("Tesseract ou Poppler absent")
    return scanned_copy(corporate, pdf_dir / "alpha-scan.pdf")


@pytest.fixture
def container(corporate, bank, tmp_path):
    settings = Settings(database_url="sqlite:///:memory:", ocr_enabled=False, llm_api_key="")
    c = build_container(settings)
    companies = tmp_path / "societes.csv"
    companies.write_text(
        "code,nom,secteur,alias\n"
        "ALPHA,Société Alpha Boissons,Biens de consommation,Alpha;Alpha Boissons;SOCIETE ALPHA BOISSONS\n"
        "BEX,Banque Exemple,Sociétés financières,Banque Exemple;BANQUE EXEMPLE\n",
        encoding="utf-8",
    )
    c.ingestion.load_companies(companies)
    c.ingestion.ingest_file(corporate, "ALPHA", url="https://example.org/alpha-2024.pdf")
    c.ingestion.ingest_file(bank, "BEX", url="https://example.org/bex-2024.pdf")
    return c
