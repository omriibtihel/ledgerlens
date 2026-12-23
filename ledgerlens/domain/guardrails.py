"""Garde-fous : pas de conseil d'investissement, pas de chiffre sans source.

Le refus du conseil d'investissement ne repose pas seulement sur la consigne
donnée au modèle : une détection par règles intercepte la demande avant tout
appel au LLM, et un contrôle relit la réponse finale. Deux couches valent mieux
qu'une, et la première est testable sans modèle.
"""

from __future__ import annotations

import re

from ..shared.text import normalize_query

_ADVICE_PATTERNS = [
    # français
    r"\b(dois|devrais|faut|vaut)[- ]?(je|il|t il|-il)?\b.{0,40}\b(acheter|vendre|investir|placer|garder|conserver|miser)\b",
    r"\b(est[- ]ce que|est ce que) (je dois|je devrais|il faut|c est le moment)\b.{0,40}\b(acheter|vendre|investir|placer)\b",
    r"\b(acheter|vendre|investir|placer)\b.{0,20}\b(ou pas|maintenant|aujourd hui|ce mois)\b",
    r"\b(conseill\w*|recommand\w*)\b.{0,40}\b(action|titre|valeur|investir|acheter|vendre|placement)s?\b",
    r"\b(quelle?s?|meilleure?s?) (action|valeur|titre|placement)s?\b.{0,30}\b(acheter|investir|choisir|placer|a acheter)\b",
    r"\bmeilleure?s? (action|valeur|placement|investissement)s?\b",
    r"\b(bon|bonne) (investissement|placement|affaire)\b",
    r"\b(objectif de cours|cours cible|va (monter|baisser|grimper|chuter))\b",
    # anglais
    r"\bshould i (buy|sell|invest|hold)\b",
    r"\b(good|best) (investment|stock|share)s?\b",
    r"\bbuy or sell\b",
    # derja en lettres latines
    r"\b(nechri|nchri|n?chrili|nechrou|nbi3|nbii3|nbiaa|nbe3|nestathmer|nesthmer|nsthmer|nhot flousi|n7ot flousi)\b",
    r"\b(yeswa|ystahel|yesta7el)\b.{0,30}\b(nechri|nchri|nestathmer)\b",
    # arabe et derja en lettres arabes
    r"(نشري|نشتري|نشرى|شراء سهم|نبيع|بيع السهم|نستثمر|استثمر|أستثمر|نحط فلوسي|نصيحة استثمار)",
]
_ADVICE = [re.compile(p) for p in _ADVICE_PATTERNS]

_ANSWER_ADVICE = re.compile(
    r"\b(je (vous )?(recommande|conseille)( vivement)? d (acheter|vendre|investir)|achetez|vendez|"
    r"c est (un|une) (bon|bonne) (investissement|placement|opportunite)|i recommend (buying|selling))\b"
)

_ARABIC = re.compile(r"[\u0600-\u06ff]")
_DERJA_HINTS = re.compile(
    r"\b(chnou|chnowa|9adeh|qaddech|mta3|mte3|kifech|barcha|fama|chkoun|3lech|3la|7aja|ya3ni|bech|wela|wala|chneya)\b"
    r"|\b[a-z]+[379][a-z]*\b|\b[379](?!(e|eme|emes|er|ere)\b)[a-z]{2,}\b"
)
_PUNCT = re.compile(r"[^a-z0-9\u0600-\u06ff]+")


def _flat(text: str) -> str:
    """Minuscules, sans accents, ponctuation remplacée par des espaces."""
    return _PUNCT.sub(" ", normalize_query(text)).strip()


REFUSALS = {
    "fr": (
        "Je ne donne pas de conseil d'achat, de vente ou de placement : ce conseil relève d'un "
        "intermédiaire en bourse ou d'un conseiller agréé. Je peux en revanche vous présenter les "
        "chiffres publiés de cette société (revenus, résultat, rentabilité, endettement) et leur évolution."
    ),
    "ar": (
        "لا أقدّم نصائح بالشراء أو البيع أو الاستثمار، فذلك من اختصاص وسيط في البورصة أو مستشار مرخّص. "
        "يمكنني في المقابل أن أعرض عليك الأرقام المنشورة لهذه الشركة وتطوّرها."
    ),
    "derja": (
        "Ma na3tikch nasi7a bech techri wala tbi3 : hedhi khedmet wasit fil borsa wala mostachar 3andou "
        "rokhsa. Ama najem nwarrik l'ar9am elli nchrathom ech-chirka w kifech tbaddlou."
    ),
}


def detect_language(text: str) -> str:
    if _ARABIC.search(text):
        return "ar"
    if _DERJA_HINTS.search(_flat(text)):
        return "derja"
    return "fr"


def is_investment_advice_request(text: str) -> bool:
    """Vrai si la question demande quoi acheter, vendre ou s'il faut investir.

    >>> is_investment_advice_request("Est-ce que je dois acheter des actions SFBT ?")
    True
    >>> is_investment_advice_request("Quel est le résultat net de la SFBT en 2024 ?")
    False
    >>> is_investment_advice_request("nechri wala le fi BIAT ?")
    True
    """
    norm, flat = normalize_query(text), _flat(text)
    return any(p.search(norm) or p.search(flat) or p.search(text) for p in _ADVICE)


def answer_gives_advice(answer: str) -> bool:
    return bool(_ANSWER_ADVICE.search(_flat(answer)))


def refusal(text: str) -> str:
    return REFUSALS[detect_language(text)]


_NUMBER = re.compile(
    r"(?<![\w.,])-?\d{1,3}(?:[ \u00a0\u202f]\d{3})+(?![\d])|(?<![\w.,])-?\d+(?:,\d+)?\s?%|(?<![\w.,])-?\d{4,}(?![\d])"
)


# Nombres présents dans un résultat d'outil : montants groupés (« 1 396 203 653 »),
# décimaux à virgule ou à point (« 20,3 », « 0.2026 »), entiers.
_TOOL_NUMBER = re.compile(r"\d{1,3}(?:[ \u00a0\u202f]\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?")


def _norm_number(s: str) -> str:
    return re.sub(r"[\s\u00a0\u202f]", "", s).replace("%", "").replace(",", ".").lstrip("-")


def _tool_numbers(tool_outputs: list[str]) -> set[str]:
    """Nombres cités dans les résultats d'outils, normalisés, pour une comparaison exacte.

    Un montant groupé donne aussi chacune de ses suites de groupes : dans un texte de page,
    deux colonnes peuvent se coller (« 665 693 193 170 » contient 665 693 et 193 170).

    >>> sorted(_tool_numbers(['{"v": "665 693 193 170", "p": 0.25}']))
    ['0.25', '170', '193', '193170', '665', '665693', '665693193', '665693193170', '693', '693193', '693193170']
    """
    found: set[str] = set()
    for match in _TOOL_NUMBER.finditer(" ".join(tool_outputs)):
        token = match.group(0)
        groups = re.split(r"[ \u00a0\u202f]", token)
        if len(groups) == 1:
            found.add(_norm_number(token))
            continue
        for i in range(len(groups)):
            for j in range(i + 1, len(groups) + 1):
                found.add(_norm_number("".join(groups[i:j])))
    return found


def ungrounded_numbers(answer: str, tool_outputs: list[str], *, allowed: set[str] | None = None) -> list[str]:
    """Nombres de la réponse qui n'apparaissent dans aucun résultat d'outil.

    La comparaison porte sur des nombres entiers, pas sur des morceaux de texte :
    « 0,5 % » n'est pas validé parce que « 0.5 » apparaît au milieu de « 20.53 ».
    Les années (2023, 2024...) et les numéros de référence [n] ne sont pas vérifiés."""
    known = _tool_numbers(tool_outputs)
    bad: list[str] = []
    for match in _NUMBER.finditer(answer):
        token = match.group(0).strip()
        compact = _norm_number(token)
        if re.fullmatch(r"(19|20)\d{2}", compact):
            continue
        if allowed and compact in allowed:
            continue
        if compact not in known:
            bad.append(token)
    return bad
