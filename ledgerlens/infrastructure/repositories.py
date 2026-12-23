"""Adaptateurs SQLAlchemy des ports de dépôt, et unité de travail.

Patron Repository : chaque dépôt traduit les lignes SQL en objets du domaine.
Patron Unit of Work : `SqlUnitOfWork` ouvre une session, expose les dépôts qui
la partagent, et valide ou annule la transaction en un seul point.
"""

from __future__ import annotations

from collections.abc import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from ..domain.models import Company, DocumentInfo, FigureRecord, PassageRecord
from ..extraction.pipeline import ExtractedFigure
from . import orm


def _company(row: orm.Company) -> Company:
    aliases = tuple(a.strip() for a in (row.aliases or "").split(";") if a.strip())
    return Company(row.code, row.name, row.sector or "", aliases)


def _document(row: orm.Document) -> DocumentInfo:
    return DocumentInfo(
        company_code=row.company.code,
        fiscal_year=row.fiscal_year,
        basis=row.basis,
        filename=row.filename,
        url=row.url or "",
        period=row.period,
        statement_format=row.statement_format,
        pages=row.pages,
        ocr_pages=tuple(int(p) for p in row.ocr_pages.split(",") if p),
        warnings=tuple(w for w in (row.warnings or "").split("\n") if w),
        sha256=row.sha256,
        id=row.id,
    )


class SqlCompanyRepository:
    def __init__(self, session: Session):
        self.session = session

    def _row(self, code: str) -> orm.Company | None:
        return self.session.scalar(select(orm.Company).where(orm.Company.code == code.upper()))

    def get(self, code: str) -> Company | None:
        row = self._row(code)
        return _company(row) if row else None

    def list(self) -> list[Company]:
        return [_company(r) for r in self.session.scalars(select(orm.Company).order_by(orm.Company.code))]

    def upsert(self, company: Company) -> None:
        row = self._row(company.code) or orm.Company(code=company.code.upper())
        row.name, row.sector, row.aliases = company.name, company.sector, ";".join(company.aliases)
        self.session.add(row)
        self.session.flush()


class SqlDocumentRepository:
    def __init__(self, session: Session):
        self.session = session

    def _row(self, company_code: str, fiscal_year: int, period: str, basis: str) -> orm.Document | None:
        return self.session.scalar(
            select(orm.Document)
            .join(orm.Company)
            .where(
                orm.Company.code == company_code.upper(),
                orm.Document.fiscal_year == fiscal_year,
                orm.Document.period == period,
                orm.Document.basis == basis,
            )
        )

    def find(self, company_code: str, fiscal_year: int, period: str, basis: str) -> DocumentInfo | None:
        row = self._row(company_code, fiscal_year, period, basis)
        return _document(row) if row else None

    def add(self, document: DocumentInfo) -> DocumentInfo:
        company = self.session.scalar(select(orm.Company).where(orm.Company.code == document.company_code.upper()))
        if company is None:
            company = orm.Company(code=document.company_code.upper(), name=document.company_code.upper())
            self.session.add(company)
            self.session.flush()
        row = orm.Document(
            company_id=company.id,
            fiscal_year=document.fiscal_year,
            period=document.period,
            basis=document.basis,
            statement_format=document.statement_format,
            url=document.url,
            filename=document.filename,
            sha256=document.sha256,
            pages=document.pages,
            ocr_pages=",".join(map(str, document.ocr_pages)),
            warnings="\n".join(document.warnings),
        )
        self.session.add(row)
        self.session.flush()
        return _document(row)

    def delete(self, document: DocumentInfo) -> None:
        row = self.session.get(orm.Document, document.id)
        if row is not None:
            self.session.delete(row)
            self.session.flush()

    def for_company(self, company_code: str) -> list[DocumentInfo]:
        rows = self.session.scalars(
            select(orm.Document)
            .join(orm.Company)
            .where(orm.Company.code == company_code.upper())
            .order_by(orm.Document.fiscal_year)
        )
        return [_document(r) for r in rows]


class SqlFigureRepository:
    def __init__(self, session: Session):
        self.session = session

    def add_many(self, document: DocumentInfo, figures: Iterable[ExtractedFigure]) -> int:
        doc = self.session.get(orm.Document, document.id)
        count = 0
        for f in figures:
            self.session.add(
                orm.Figure(
                    document_id=doc.id,
                    company_id=doc.company_id,
                    fiscal_year=f.fiscal_year,
                    item=f.item,
                    value=f.value,
                    printed=f.printed,
                    scale=f.scale,
                    page=f.page,
                    label=f.label,
                    statement=f.statement,
                    method=f.method,
                    confidence=f.confidence,
                    is_comparative=f.fiscal_year != document.fiscal_year,
                )
            )
            count += 1
        self.session.flush()
        return count

    def find(self, company_code: str, item: str, fiscal_year: int, basis: str | None = None) -> list[FigureRecord]:
        stmt = (
            select(orm.Figure, orm.Document)
            .join(orm.Document, orm.Figure.document_id == orm.Document.id)
            .join(orm.Company, orm.Document.company_id == orm.Company.id)
            .where(
                orm.Company.code == company_code.upper(), orm.Figure.item == item, orm.Figure.fiscal_year == fiscal_year
            )
        )
        if basis:
            stmt = stmt.where(orm.Document.basis == basis)
        records = []
        for figure, doc in self.session.execute(stmt).all():
            records.append(
                FigureRecord(
                    company_code=company_code.upper(),
                    fiscal_year=figure.fiscal_year,
                    item=figure.item,
                    value=figure.value,
                    printed=figure.printed,
                    scale=figure.scale,
                    page=figure.page,
                    label=figure.label,
                    statement=figure.statement,
                    method=figure.method,
                    confidence=figure.confidence,
                    is_comparative=figure.is_comparative,
                    document=_document(doc),
                )
            )
        return records


class SqlPassageRepository:
    def __init__(self, session: Session):
        self.session = session

    def add_many(self, document: DocumentInfo, pages: dict[int, str]) -> int:
        count = 0
        for page, text in pages.items():
            if text.strip():
                self.session.add(orm.Passage(document_id=document.id, page=page, text=text))
                count += 1
        self.session.flush()
        return count

    def all(self, company_code: str | None = None) -> list[PassageRecord]:
        stmt = select(orm.Passage, orm.Document).join(orm.Document, orm.Passage.document_id == orm.Document.id)
        if company_code:
            stmt = stmt.join(orm.Company, orm.Document.company_id == orm.Company.id).where(
                orm.Company.code == company_code.upper()
            )
        return [PassageRecord(_document(doc), p.page, p.text) for p, doc in self.session.execute(stmt).all()]


class SqlUnitOfWork:
    def __init__(self, session_factory: sessionmaker):
        self.session_factory = session_factory

    def __enter__(self) -> SqlUnitOfWork:
        self.session = self.session_factory()
        self.companies = SqlCompanyRepository(self.session)
        self.documents = SqlDocumentRepository(self.session)
        self.figures = SqlFigureRepository(self.session)
        self.passages = SqlPassageRepository(self.session)
        return self

    def __exit__(self, exc_type, *exc: object) -> None:
        if exc_type is not None:
            self.rollback()
        self.session.close()

    def commit(self) -> None:
        self.session.commit()

    def rollback(self) -> None:
        self.session.rollback()


class SqlUnitOfWorkFactory:
    def __init__(self, session_factory: sessionmaker):
        self.session_factory = session_factory

    def __call__(self) -> SqlUnitOfWork:
        return SqlUnitOfWork(self.session_factory)
