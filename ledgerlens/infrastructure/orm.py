"""Tables de la base (SQLAlchemy 2.0).

SQLite suffit pour développer et tester ; en production, l'URL de la base pointe
vers PostgreSQL (voir docker-compose.yml). Les montants sont stockés en dinars,
en entiers (BigInteger) : jamais de flottants pour de l'argent.

Seuls les dépôts (`repositories.py`) importent ce module.
"""

from __future__ import annotations

import os
from datetime import UTC, datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    create_engine,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, sessionmaker

DEFAULT_URL = "sqlite:///data/ledgerlens.db"


class Base(DeclarativeBase):
    pass


class Company(Base):
    __tablename__ = "companies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True, index=True)  # ex. « BT », « SFBT »
    name: Mapped[str] = mapped_column(String(200))
    sector: Mapped[str] = mapped_column(String(50), default="")  # secteur boursier
    aliases: Mapped[str] = mapped_column(Text, default="")  # noms alternatifs, séparés par « ; »

    documents: Mapped[list[Document]] = relationship(back_populates="company")


class Document(Base):
    __tablename__ = "documents"
    __table_args__ = (UniqueConstraint("company_id", "fiscal_year", "period", "basis"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), index=True)
    fiscal_year: Mapped[int] = mapped_column(Integer)
    period: Mapped[str] = mapped_column(String(10), default="annual")  # « annual » ou « S1 »
    basis: Mapped[str] = mapped_column(String(20))  # « individual » ou « consolidated »
    statement_format: Mapped[str] = mapped_column(String(20), default="corporate")  # ou « bank »
    url: Mapped[str] = mapped_column(Text, default="")
    filename: Mapped[str] = mapped_column(String(300))
    sha256: Mapped[str] = mapped_column(String(64))
    pages: Mapped[int] = mapped_column(Integer, default=0)
    ocr_pages: Mapped[str] = mapped_column(String(200), default="")
    warnings: Mapped[str] = mapped_column(Text, default="")
    ingested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC))

    company: Mapped[Company] = relationship(back_populates="documents")
    figures: Mapped[list[Figure]] = relationship(back_populates="document", cascade="all, delete-orphan")
    passages: Mapped[list[Passage]] = relationship(back_populates="document", cascade="all, delete-orphan")


class Figure(Base):
    """Un chiffre extrait : un poste, pour un exercice, lu à une page précise."""

    __tablename__ = "figures"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id"), index=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), index=True)
    fiscal_year: Mapped[int] = mapped_column(Integer, index=True)
    item: Mapped[str] = mapped_column(String(60), index=True)
    value: Mapped[int] = mapped_column(BigInteger)  # en dinars
    printed: Mapped[str] = mapped_column(String(40))
    scale: Mapped[int] = mapped_column(Integer)
    page: Mapped[int] = mapped_column(Integer)
    label: Mapped[str] = mapped_column(Text)
    statement: Mapped[str] = mapped_column(String(20))
    method: Mapped[str] = mapped_column(String(10))
    confidence: Mapped[float] = mapped_column(Float)
    is_comparative: Mapped[bool] = mapped_column(Boolean, default=False)

    document: Mapped[Document] = relationship(back_populates="figures")


class Passage(Base):
    """Texte d'une page, indexé pour la recherche documentaire."""

    __tablename__ = "passages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id"), index=True)
    page: Mapped[int] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(Text)

    document: Mapped[Document] = relationship(back_populates="passages")


def make_session_factory(url: str = DEFAULT_URL):
    """Crée le moteur et les tables (le schéma est petit ; des migrations Alembic
    prendront le relais quand il évoluera en production)."""
    if url.startswith("sqlite:///") and ":memory:" not in url:
        os.makedirs(os.path.dirname(url.removeprefix("sqlite:///")) or ".", exist_ok=True)
    kwargs = {}
    if url.startswith("sqlite") and ":memory:" in url:
        from sqlalchemy.pool import StaticPool

        kwargs = {"connect_args": {"check_same_thread": False}, "poolclass": StaticPool}
    elif url.startswith("sqlite"):
        kwargs = {"connect_args": {"check_same_thread": False}}
    engine = create_engine(url, future=True, **kwargs)
    Base.metadata.create_all(engine)
    return sessionmaker(engine, expire_on_commit=False, future=True)
