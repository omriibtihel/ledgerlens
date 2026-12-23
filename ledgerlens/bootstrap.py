"""Racine de composition : le seul endroit où les implémentations concrètes sont choisies.

Injection de dépendances sans framework : `build_container` assemble les
adaptateurs (SQLAlchemy, BM25, Groq) et les services. L'API, la ligne de
commande et les tests appellent cette fonction, avec leurs propres réglages
ou leurs propres doublures (un client LLM scénarisé, une base en mémoire).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from .application.agent.agent import Agent
from .application.agent.tools import FinanceToolkit
from .application.documents import DocumentSearchService
from .application.finance import FinanceService
from .application.ingestion import IngestionService
from .application.ports import ChatClient, SearchIndex, UnitOfWorkFactory
from .config import Settings
from .extraction.pipeline import StatementExtractor
from .extraction.readers import PdfLoader, TesseractOcrReader
from .infrastructure.orm import make_session_factory
from .infrastructure.repositories import SqlUnitOfWorkFactory
from .infrastructure.search_bm25 import Bm25SearchIndex


@dataclass
class Container:
    settings: Settings
    uow_factory: UnitOfWorkFactory
    extractor: StatementExtractor
    search_index: SearchIndex
    ingestion: IngestionService
    finance: FinanceService
    documents: DocumentSearchService
    chat_client_factory: Callable[[], ChatClient]

    def toolkit(self) -> FinanceToolkit:
        return FinanceToolkit(self.finance, self.documents)

    def agent(self, client: ChatClient | None = None) -> Agent:
        return Agent(client or self.chat_client_factory(), self.toolkit, max_steps=self.settings.agent_max_steps)


def build_container(settings: Settings | None = None, *, chat_client: ChatClient | None = None) -> Container:
    settings = settings or Settings.from_env()
    uow_factory = SqlUnitOfWorkFactory(make_session_factory(settings.database_url))
    ocr = TesseractOcrReader(settings.ocr_lang) if settings.ocr_enabled else None
    extractor = StatementExtractor(PdfLoader(ocr_reader=ocr))
    search_index = Bm25SearchIndex(uow_factory)
    finance = FinanceService(uow_factory)

    def chat_client_factory() -> ChatClient:
        if chat_client is not None:
            return chat_client
        from .infrastructure.llm import OpenAICompatClient

        return OpenAICompatClient(
            model=settings.llm_model, base_url=settings.llm_base_url, api_key=settings.llm_api_key
        )

    return Container(
        settings=settings,
        uow_factory=uow_factory,
        extractor=extractor,
        search_index=search_index,
        ingestion=IngestionService(uow_factory, extractor),
        finance=finance,
        documents=DocumentSearchService(search_index, finance),
        chat_client_factory=chat_client_factory,
    )
