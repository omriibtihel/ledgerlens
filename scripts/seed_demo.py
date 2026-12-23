"""Prépare une base de démonstration pour essayer l'assistant sans les PDF de la BVMT.

Génère deux états financiers fictifs (ceux des tests) puis les ingère dans une base
séparée, data/demo.db, pour ne pas mélanger ces chiffres inventés avec les vrais :

    python scripts/seed_demo.py

Sociétés fictives : ALPHA (Société Alpha Boissons, comptes consolidés, en dinars)
et BEX (Banque Exemple, comptes individuels, en milliers de dinars), exercice 2024
avec 2023 en comparatif. Nécessite les dépendances de développement (reportlab).
"""

from __future__ import annotations

import argparse
import dataclasses
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests" / "integration"))

from pdf_factory import bank_pdf, corporate_pdf  # noqa: E402

from ledgerlens.bootstrap import build_container  # noqa: E402
from ledgerlens.config import Settings  # noqa: E402

DEMO_COMPANIES = (
    "code,nom,secteur,alias\n"
    "ALPHA,Société Alpha Boissons,Biens de consommation,Alpha;Alpha Boissons;SOCIETE ALPHA BOISSONS\n"
    "BEX,Banque Exemple,Sociétés financières,Banque Exemple;BANQUE EXEMPLE\n"
)


def seed(out_dir: Path, database_url: str) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    settings = dataclasses.replace(Settings.from_env(), database_url=database_url, ocr_enabled=False)
    container = build_container(settings)

    companies = out_dir / "societes_demo.csv"
    companies.write_text(DEMO_COMPANIES, encoding="utf-8")
    print(f"  {container.ingestion.load_companies(companies)} sociétés fictives chargées")

    documents = (
        (corporate_pdf(out_dir / "alpha-etats-financiers-consolides-2024.pdf"), "ALPHA"),
        (bank_pdf(out_dir / "bex-etats-financiers-individuels-2024.pdf"), "BEX"),
    )
    for pdf, code in documents:
        report = container.ingestion.ingest_file(pdf, code, url=f"demo://{pdf.name}")
        print(f"  {code} {report.fiscal_year} {report.basis} : {report.figures} chiffres ({pdf.name})")
        for warning in report.warnings:
            print(f"    ! {warning}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out-dir", type=Path, default=ROOT / "data" / "demo")
    parser.add_argument("--database-url", default="sqlite:///data/demo.db")
    args = parser.parse_args()
    seed(args.out_dir, args.database_url)
    print(
        "\nBase de démonstration prête. Dans PowerShell, avant les commandes de l'assistant :\n"
        f'  $env:LEDGERLENS_DATABASE_URL="{args.database_url}"'
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
