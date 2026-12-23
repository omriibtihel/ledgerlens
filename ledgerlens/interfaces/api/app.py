"""API HTTP (FastAPI). Couche mince : valide les entrées, appelle les services, formate les sorties.

Lancement : `uvicorn ledgerlens.interfaces.api.main:app --reload`, puis la
documentation interactive sur http://localhost:8000/docs.
"""

from __future__ import annotations

import json
import queue
import threading
from collections.abc import Iterator

from fastapi import FastAPI, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse

from ...bootstrap import Container, build_container
from ...domain.errors import DataNotFound, LedgerLensError, UnknownCompany, UnknownMetric
from ...domain.models import SourceRef
from ...extraction.amounts import format_dt
from .schemas import (
    AskIn,
    AskOut,
    CompanyOut,
    CompareRowOut,
    FigureOut,
    RatioInputOut,
    RatioOut,
    SearchHitOut,
    SourceOut,
)


def _source(s: SourceRef) -> SourceOut:
    return SourceOut(
        document=s.document,
        url=s.url,
        page=s.page,
        label=s.label,
        printed=s.printed,
        scale=s.scale,
        method=s.method,
        basis=s.basis,
        is_comparative=s.is_comparative,
    )


def create_app(container: Container | None = None) -> FastAPI:
    container = container or build_container()
    app = FastAPI(
        title="LedgerLens",
        version="0.1.0",
        description="Chiffres publiés des sociétés cotées à la Bourse de Tunis, avec leur source.",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(container.settings.cors_origins),
        allow_methods=["GET", "POST"],
        allow_headers=["*"],
    )

    @app.exception_handler(LedgerLensError)
    def domain_error(_: Request, exc: LedgerLensError) -> JSONResponse:
        status = 404 if isinstance(exc, (UnknownCompany, DataNotFound)) else 400
        body = {"detail": str(exc)}
        if isinstance(exc, UnknownMetric):
            body["available"] = exc.available
        return JSONResponse(body, status_code=status)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/companies", response_model=list[CompanyOut])
    def companies() -> list[CompanyOut]:
        return [
            CompanyOut(code=c.code, name=c.name, sector=c.sector, fiscal_years=years)
            for c, years in container.finance.companies()
        ]

    @app.get("/metrics")
    def metrics() -> dict:
        return container.finance.metrics()

    @app.get("/companies/{company}/figures/{item}", response_model=FigureOut)
    def figure(company: str, item: str, year: int, basis: str = "auto") -> FigureOut:
        f = container.finance.figure(company, year, item, basis)
        return FigureOut(
            company=f.company.code,
            fiscal_year=f.fiscal_year,
            item=f.item,
            label=f.label,
            value_dt=f.value,
            formatted=format_dt(f.value),
            basis=f.basis,
            confidence=f.confidence,
            source=_source(f.source),
        )

    @app.get("/companies/{company}/ratios/{ratio}", response_model=RatioOut)
    def ratio(company: str, ratio: str, year: int, basis: str = "auto") -> RatioOut:
        o = container.finance.ratio(company, year, ratio, basis)
        r = o.result
        return RatioOut(
            company=o.company.code,
            fiscal_year=o.fiscal_year,
            ratio=r.key,
            label=r.label,
            formula=r.formula,
            basis=o.basis,
            value=r.value,
            formatted=r.as_percent(),
            error=r.error,
            inputs=[
                RatioInputOut(
                    item=i.item,
                    fiscal_year=i.fiscal_year,
                    value_dt=i.value,
                    source=_source(i.source) if i.source else None,
                )
                for i in r.inputs
            ],
        )

    @app.get("/compare", response_model=list[CompareRowOut])
    def compare(
        year: int,
        metric: str,
        companies: str = Query(..., description="Codes séparés par des virgules"),
        basis: str = "auto",
    ) -> list[CompareRowOut]:
        rows = container.finance.compare([c for c in companies.split(",") if c.strip()], year, metric, basis)
        return [
            CompareRowOut(
                company=r.company_code,
                value=r.value,
                formatted=r.formatted or (format_dt(r.value) if isinstance(r.value, int) else None),
                error=r.error,
                sources=[_source(s) for s in r.sources],
            )
            for r in rows
        ]

    @app.get("/search", response_model=list[SearchHitOut])
    def search(q: str = Query(..., min_length=2), company: str | None = None, k: int = 5) -> list[SearchHitOut]:
        return [
            SearchHitOut(
                company=h.company_code,
                fiscal_year=h.document.fiscal_year,
                page=h.page,
                snippet=h.snippet,
                score=h.score,
                document=h.document.filename,
                url=h.document.url,
            )
            for h in container.documents.search(q, company, k)
        ]

    @app.post("/ask", response_model=AskOut)
    def ask(body: AskIn) -> AskOut:
        answer = container.agent().ask(body.question, body.history)
        return AskOut(
            question=answer.question,
            answer=answer.text,
            refused=answer.refused,
            citations=answer.citations,
            ungrounded=answer.ungrounded,
            tools_used=[t.name for t in answer.trace],
            steps=answer.steps,
        )

    @app.post("/ask/stream")
    def ask_stream(body: AskIn) -> StreamingResponse:
        """Flux SSE : un événement par outil appelé, puis la réponse complète."""
        events: queue.Queue = queue.Queue()

        def run() -> None:
            try:
                answer = container.agent().ask(
                    body.question, body.history, on_event=lambda kind, data: events.put((kind, data))
                )
                events.put(
                    (
                        "answer",
                        {
                            "answer": answer.text,
                            "refused": answer.refused,
                            "citations": answer.citations,
                            "ungrounded": answer.ungrounded,
                        },
                    )
                )
            except Exception as exc:  # l'erreur est transmise au client au lieu de couper le flux
                events.put(("error", {"detail": str(exc)}))
            events.put(None)

        threading.Thread(target=run, daemon=True).start()

        def stream() -> Iterator[str]:
            while (item := events.get()) is not None:
                kind, data = item
                yield f"event: {kind}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"

        return StreamingResponse(stream(), media_type="text/event-stream")

    return app
