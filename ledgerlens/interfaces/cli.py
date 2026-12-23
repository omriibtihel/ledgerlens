"""Ligne de commande : `ledgerlens <commande>` (ou `python -m ledgerlens <commande>`).

Commandes principales, dans l'ordre d'utilisation :
    companies data/societes.csv          charger les sociétés
    extract FICHIER.pdf                  tester l'extraction d'un PDF, sans rien enregistrer
    ingest-manifest data/documents.csv   ingérer tous les PDF téléchargés
    reference RAPPORT.pdf --year 2025    produire eval/reference.csv depuis la note BVMT
    eval-extraction eval/reference.csv   mesurer l'exactitude de l'extraction
    ask "question"                       interroger l'agent (clé GROQ_API_KEY requise)
    eval-questions eval/questions.jsonl  évaluer l'agent
    serve                                lancer l'API
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

from ..bootstrap import build_container
from ..config import Settings
from ..domain.errors import LedgerLensError
from ..extraction.amounts import format_dt
from ..extraction.pipeline import summarize


def _cmd_companies(c, args) -> None:
    print(f"{c.ingestion.load_companies(args.csv)} sociétés chargées")


_DOWNLOAD_HINT = (
    "  pour télécharger les PDF de data/documents.csv : python scripts/download.py fetch\n"
    "  si le site refuse le téléchargement automatique : python scripts/download.py open, puis import\n"
    "  pour voir les fichiers présents ou manquants : python scripts/download.py check"
)


def _require_pdf(path: str) -> Path:
    """Vérifie que le fichier existe et ressemble à un PDF, avant de l'ouvrir."""
    pdf = Path(path)
    if not pdf.is_file():
        raise LedgerLensError(f"fichier introuvable : {pdf}\n{_DOWNLOAD_HINT}")
    with open(pdf, "rb") as fh:
        if b"%PDF" not in fh.read(1024):
            raise LedgerLensError(f"{pdf} n'est pas un PDF (page d'erreur enregistrée à sa place ?)\n{_DOWNLOAD_HINT}")
    return pdf


def _cmd_extract(c, args) -> None:
    pdf = _require_pdf(args.pdf)
    print(summarize(c.extractor.extract(pdf)))


def _cmd_ingest(c, args) -> None:
    pdf = _require_pdf(args.pdf)
    r = c.ingestion.ingest_file(pdf, args.company, fiscal_year=args.year, basis=args.basis, url=args.url or "")
    print(
        f"{r.company_code} {r.fiscal_year} {r.basis} : {r.figures} chiffres"
        + (f", OCR pages {r.ocr_pages}" if r.ocr_pages else "")
    )
    for w in r.warnings:
        print(f"  ! {w}")


def _cmd_ingest_manifest(c, args) -> None:
    report = c.ingestion.ingest_manifest(args.manifest, args.raw_dir)
    for r in report.ingested:
        flag = " !" if r.warnings else ""
        print(f"  {r.company_code} {r.fiscal_year} {r.basis} : {r.figures} chiffres{flag}")
    print(f"{len(report.ingested)} documents ingérés, {len(report.missing)} absents, {len(report.failed)} en échec")
    for path, error in report.failed:
        print(f"  échec {path} : {error}")


def _cmd_show(c, args) -> None:
    from ..domain.taxonomy import ITEMS_BY_KEY

    for item in ITEMS_BY_KEY:
        try:
            f = c.finance.figure(args.company, args.year, item, args.basis)
        except LedgerLensError:
            continue
        s = f.source
        print(f"  {f.label:<48} {format_dt(f.value):>22}  {s.document} p.{s.page} [{s.method}]")


def _cmd_ratio(c, args) -> None:
    o = c.finance.ratio(args.company, args.year, args.ratio, args.basis)
    r = o.result
    print(f"{r.label} ({o.company.code}, {o.fiscal_year}, {o.basis}) = {r.as_percent() or r.error}")
    print(f"  formule : {r.formula}")
    for i in r.inputs:
        print(f"  {i.item} {i.fiscal_year} = {format_dt(i.value)} ({i.source.document} p.{i.source.page})")


def _cmd_reference(c, args) -> None:
    from ..application.evaluation.reference import parse_report_text, report_to_reference, write_reference_csv

    path = Path(args.report)
    if path.suffix.lower() == ".pdf":
        import pdfplumber

        with pdfplumber.open(path) as pdf:
            text = "\n".join(page.extract_text() or "" for page in pdf.pages)
    else:
        text = path.read_text(encoding="utf-8")
    lines = parse_report_text(text)
    names = {co.code: [co.name, *co.aliases] for co in (company for company, _ in c.finance.companies())}
    values, unknown = report_to_reference(lines, args.year, names, source=path.name)
    write_reference_csv(args.out, values)
    print(f"{len(lines)} lignes lues, {len(values)} valeurs écrites dans {args.out}")
    if unknown:
        print("  noms non reconnus (ajouter un alias dans societes.csv) : " + ", ".join(unknown))


def _cmd_eval_extraction(c, args) -> None:
    from ..application.evaluation.extraction import evaluate_extraction
    from ..application.evaluation.extraction import summarize as summary
    from ..application.evaluation.reference import load_reference_csv

    print(summary(evaluate_extraction(c.uow_factory, load_reference_csv(args.reference))))


def _cmd_ask(c, args) -> None:
    answer = c.agent().ask(args.question)
    print(answer.text)
    for cit in answer.citations:
        print(f"  [{cit['ref']}] {cit['document']} p.{cit['page']}")
    if args.verbose:
        for t in answer.trace:
            print(f"  outil {t.name}({json.dumps(t.arguments, ensure_ascii=False)}) {t.duration_ms} ms")


def _cmd_eval_questions(c, args) -> None:
    from ..application.evaluation.questions import evaluate_questions, load_questions
    from ..application.evaluation.questions import summarize as summary

    print(summary(evaluate_questions(c.agent(), load_questions(args.questions))))


def _cmd_serve(c, args) -> None:
    import uvicorn

    from .api.app import create_app

    uvicorn.run(create_app(c), host=args.host, port=args.port)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ledgerlens", description="Chiffres des sociétés cotées à la BVMT, avec leur source."
    )
    parser.add_argument("-v", "--verbose", action="store_true")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("companies", help="charger data/societes.csv")
    p.add_argument("csv")
    p.set_defaults(fn=_cmd_companies)
    p = sub.add_parser("extract", help="extraire un PDF sans l'enregistrer")
    p.add_argument("pdf")
    p.set_defaults(fn=_cmd_extract)
    p = sub.add_parser("ingest", help="ingérer un PDF")
    p.add_argument("pdf")
    p.add_argument("--company", required=True)
    p.add_argument("--year", type=int)
    p.add_argument("--basis", choices=["individual", "consolidated"])
    p.add_argument("--url")
    p.set_defaults(fn=_cmd_ingest)
    p = sub.add_parser("ingest-manifest", help="ingérer les PDF listés dans data/documents.csv")
    p.add_argument("manifest")
    p.add_argument("--raw-dir", default="data/raw")
    p.set_defaults(fn=_cmd_ingest_manifest)
    for name, fn in (("show", _cmd_show),):
        p = sub.add_parser(name, help="afficher les chiffres d'une société")
        p.add_argument("company")
        p.add_argument("--year", type=int, required=True)
        p.add_argument("--basis", default="auto")
        p.set_defaults(fn=fn)
    p = sub.add_parser("ratio", help="calculer un ratio")
    p.add_argument("company")
    p.add_argument("ratio")
    p.add_argument("--year", type=int, required=True)
    p.add_argument("--basis", default="auto")
    p.set_defaults(fn=_cmd_ratio)
    p = sub.add_parser("reference", help="produire les valeurs de référence depuis la note BVMT")
    p.add_argument("report")
    p.add_argument("--year", type=int, required=True)
    p.add_argument("--out", default="eval/reference.csv")
    p.set_defaults(fn=_cmd_reference)
    p = sub.add_parser("eval-extraction", help="évaluer l'extraction")
    p.add_argument("reference")
    p.set_defaults(fn=_cmd_eval_extraction)
    p = sub.add_parser("ask", help="poser une question à l'agent")
    p.add_argument("question")
    p.set_defaults(fn=_cmd_ask)
    p = sub.add_parser("eval-questions", help="évaluer l'agent")
    p.add_argument("questions")
    p.set_defaults(fn=_cmd_eval_questions)
    p = sub.add_parser("serve", help="lancer l'API")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8000)
    p.set_defaults(fn=_cmd_serve)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(level=logging.INFO if args.verbose else logging.WARNING, format="%(levelname)s %(message)s")
    container = build_container(Settings.from_env())
    try:
        args.fn(container, args)
    except LedgerLensError as exc:
        print(f"erreur : {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
