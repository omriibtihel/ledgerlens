"""Outils exposés au modèle de langage, et registre des citations.

Patron Registry : chaque outil est déclaré une fois, avec son schéma JSON, par
le décorateur `@tool`. Le registre produit la liste des schémas envoyée au
modèle et répartit les appels. Ajouter un outil = écrire une méthode décorée.

Chaque chiffre renvoyé au modèle porte une référence `ref` vers sa source ; le
modèle la cite sous la forme [n], et la réponse finale liste ces sources.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from typing import Any

from ...domain.errors import LedgerLensError
from ...domain.models import SourceRef
from ...domain.ratios import RATIOS
from ...domain.taxonomy import ITEMS_BY_KEY
from ...extraction.amounts import format_dt
from ..documents import DocumentSearchService
from ..finance import FinanceService

_UNITS = {1: "dinars", 1000: "milliers de dinars", 1_000_000: "millions de dinars"}


@dataclass
class Citation:
    ref: int
    source: SourceRef

    def to_dict(self) -> dict[str, Any]:
        return {"ref": self.ref, **asdict(self.source)}


@dataclass
class CitationRegistry:
    """Numérote les sources, sans doublon (même document, même page)."""

    items: list[Citation] = field(default_factory=list)

    def add(self, source: SourceRef) -> int:
        for c in self.items:
            if (c.source.document, c.source.page, c.source.company_code) == (
                source.document,
                source.page,
                source.company_code,
            ):
                return c.ref
        citation = Citation(len(self.items) + 1, source)
        self.items.append(citation)
        return citation.ref

    def get(self, ref: int) -> Citation | None:
        return next((c for c in self.items if c.ref == ref), None)


@dataclass
class _Tool:
    name: str
    description: str
    parameters: dict[str, Any]
    handler: Callable[..., dict[str, Any]]

    def schema(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {"name": self.name, "description": self.description, "parameters": self.parameters},
        }


def tool(name: str, description: str, parameters: dict[str, Any]):
    """Déclare une méthode comme outil appelable par le modèle."""

    def decorate(fn):
        fn.__tool__ = (name, description, parameters)
        return fn

    return decorate


_BASIS = {
    "type": "string",
    "enum": ["auto", "individual", "consolidated"],
    "description": "Base des états : auto (consolidés s'ils existent), individual ou consolidated.",
}


class FinanceToolkit:
    """Les outils d'une conversation. Une instance par question : le registre des citations lui est propre."""

    def __init__(self, finance: FinanceService, documents: DocumentSearchService):
        self.finance = finance
        self.documents = documents
        self.citations = CitationRegistry()
        self._tools: dict[str, _Tool] = {}
        for attr in dir(self):
            fn = getattr(self, attr)
            if callable(fn) and hasattr(fn, "__tool__"):
                name, description, parameters = fn.__tool__
                self._tools[name] = _Tool(name, description, parameters, fn)

    # ------------------------------------------------------------- registre
    def schemas(self) -> list[dict[str, Any]]:
        return [t.schema() for t in sorted(self._tools.values(), key=lambda t: t.name)]

    def dispatch(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        tool_ = self._tools.get(name)
        if tool_ is None:
            return {"erreur": f"outil inconnu : {name}"}
        try:
            return tool_.handler(**arguments)
        except LedgerLensError as exc:
            return {"erreur": str(exc)}
        except TypeError as exc:
            return {"erreur": f"arguments invalides pour {name} : {exc}"}

    def _source(self, source: SourceRef) -> dict[str, Any]:
        return {
            "ref": self.citations.add(source),
            "document": source.document,
            "page": source.page,
            "intitule": source.label,
            "montant_imprime": source.printed,
            "unite": _UNITS.get(source.scale, str(source.scale)),
            "base": source.basis,
            "lecture": "OCR, à vérifier" if source.method == "ocr" else "texte",
            "comparatif_publie_en_n_plus_1": source.is_comparative,
        }

    # ---------------------------------------------------------------- outils
    @tool("list_companies", "Liste les sociétés disponibles et leurs exercices.", {"type": "object", "properties": {}})
    def list_companies(self) -> dict[str, Any]:
        return {
            "societes": [
                {"code": c.code, "nom": c.name, "secteur": c.sector, "exercices": years}
                for c, years in self.finance.companies()
            ]
        }

    @tool(
        "list_metrics", "Liste les postes comptables et les ratios disponibles.", {"type": "object", "properties": {}}
    )
    def list_metrics(self) -> dict[str, Any]:
        return self.finance.metrics()

    @tool(
        "get_figure",
        "Renvoie un chiffre publié (poste comptable) d'une société pour un exercice, avec sa source.",
        {
            "type": "object",
            "properties": {
                "company": {"type": "string", "description": "Code ou nom de la société, par exemple BT ou SFBT."},
                "year": {"type": "integer"},
                "item": {"type": "string", "enum": list(ITEMS_BY_KEY)},
                "basis": _BASIS,
            },
            "required": ["company", "year", "item"],
        },
    )
    def get_figure(self, company: str, year: int, item: str, basis: str = "auto") -> dict[str, Any]:
        f = self.finance.figure(company, int(year), item, basis)
        return {
            "societe": f.company.code,
            "nom": f.company.name,
            "exercice": f.fiscal_year,
            "poste": f.item,
            "libelle": f.label,
            "valeur_dt": f.value,
            "valeur_formatee": format_dt(f.value),
            "source": self._source(f.source),
        }

    @tool(
        "compute_ratio",
        "Calcule un ratio financier par code, à partir des chiffres publiés ; renvoie la formule et les données.",
        {
            "type": "object",
            "properties": {
                "company": {"type": "string"},
                "year": {"type": "integer"},
                "ratio": {"type": "string", "enum": list(RATIOS)},
                "basis": _BASIS,
            },
            "required": ["company", "year", "ratio"],
        },
    )
    def compute_ratio(self, company: str, year: int, ratio: str, basis: str = "auto") -> dict[str, Any]:
        o = self.finance.ratio(company, int(year), ratio, basis)
        r = o.result
        payload: dict[str, Any] = {
            "societe": o.company.code,
            "exercice": o.fiscal_year,
            "ratio": r.key,
            "libelle": r.label,
            "formule": r.formula,
            "base": o.basis,
            "donnees": [
                {
                    "poste": i.item,
                    "exercice": i.fiscal_year,
                    "valeur_dt": i.value,
                    "valeur_formatee": format_dt(i.value),
                    "source": self._source(i.source),
                }
                for i in r.inputs
                if i.source
            ],
        }
        if r.error:
            payload["erreur"] = r.error
        else:
            payload["valeur"] = round(r.value, 6) if r.value is not None else None
            payload["valeur_formatee"] = r.as_percent()
        return payload

    @tool(
        "compare",
        "Compare jusqu'à cinq sociétés sur un poste ou un ratio pour un exercice.",
        {
            "type": "object",
            "properties": {
                "companies": {"type": "array", "items": {"type": "string"}, "maxItems": 5},
                "year": {"type": "integer"},
                "metric": {"type": "string", "description": "Clé d'un poste ou d'un ratio (voir list_metrics)."},
                "basis": _BASIS,
            },
            "required": ["companies", "year", "metric"],
        },
    )
    def compare(self, companies: list[str], year: int, metric: str, basis: str = "auto") -> dict[str, Any]:
        rows = self.finance.compare(companies, int(year), metric, basis)
        label = RATIOS[metric].label if metric in RATIOS else ITEMS_BY_KEY[metric].label
        return {
            "indicateur": metric,
            "libelle": label,
            "exercice": int(year),
            "lignes": [
                {
                    "societe": r.company_code,
                    "valeur": r.value,
                    "valeur_formatee": r.formatted or (format_dt(r.value) if isinstance(r.value, int) else None),
                    "refs": [self._source(s)["ref"] for s in r.sources],
                    "erreur": r.error,
                }
                for r in rows
            ],
        }

    @tool(
        "search_documents",
        "Cherche dans le texte des états financiers et des notes (explications, commentaires).",
        {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "company": {"type": "string"},
                "k": {"type": "integer", "minimum": 1, "maximum": 8},
            },
            "required": ["query"],
        },
    )
    def search_documents(self, query: str, company: str | None = None, k: int = 4) -> dict[str, Any]:
        hits = self.documents.search(query, company, k)
        results = []
        for h in hits:
            source = SourceRef(
                h.company_code, h.document.fiscal_year, h.document.basis, h.document.filename, h.document.url, h.page
            )
            results.append(
                {
                    "ref": self.citations.add(source),
                    "societe": h.company_code,
                    "exercice": h.document.fiscal_year,
                    "page": h.page,
                    "extrait": h.snippet,
                }
            )
        return {"resultats": results}
