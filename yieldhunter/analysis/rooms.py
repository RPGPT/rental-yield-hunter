"""Detection of room, student-residence, coliving, and non-apartment rental listings."""

from __future__ import annotations

import re
from typing import Optional

from yieldhunter.analysis.rented import strip_accents

_ROOM_PROPERTY_TYPES: set[str] = {"room", "quarto", "quartos"}
_EXCLUDED_RENTAL_AGENCIES: tuple[str, ...] = ("uniplaces",)

_ROOM_URL_RE = re.compile(r"/(?:alugar|arrendar)-quartos?-", re.IGNORECASE)

# Whole-apartment bedroom count phrases ("Apartamento com 1 quarto para arrendar",
# "Casa com 2 quartos") that describe an entire unit rather than a room rental.
_WHOLE_APARTMENT_BEDROOM_RE = re.compile(
    r"\b(?:apartamento|casa|moradia|flat|loft|duplex|t\d(?:\+\d)?)\s+(?:com|de)\s+(?:\d+|um|uma|dois|duas|tres|quatro|cinco|seis)\s+quartos?\b",
    re.IGNORECASE,
)

_TITLE_ROOM_RE = re.compile(
    r"|".join(
        [
            r"^\s*(?:quartos?|rooms?|private\s+rooms?|shared\s+rooms?|single\s+rooms?|double\s+rooms?|bed\s+in|camas?\s+em|beliches?)\b",
            r"^\s*suites?\s+(?:para|em|num|numa|mobilad|privad|individu|estudant|com\s+despesas|c/)",
            r"^\s*residencia\b",
            r"\bresidencia\s+(?:estudantil|universitaria|com\s+\d+\s+quartos?)\b",
            r"\b(?:coliving|co-living)\b",
            r"\b(?:arrend[ao]-?se|alug[ao]-?se|arrendo|alugo|arrendar|alugar|disponibiliza-?se)\s+(?:(?:1|um|uma|\d+)\s+)?quartos?\b",
            r"\b(?:arrendamento|aluguer)\s+de\s+(?:(?:1|um|uma|\d+)\s+)?quartos?\b",
            r"\bquartos?\s+(?:para\s+(?:arrendar|alugar|estudantes?|raparigas?|rapazes?|meninas?|senhoras?|jovens?)|individuai?s?|partilhad[oa]s?|dupl[oa]s?|privad[oa]s?|em\s+(?:apartamento|casa|moradia|t\d)|num\s+(?:apartamento|t\d)|disponive(?:l|is))\b",
            r"\b(?:quartos?\s+ou\s+apartamento|apartamento(?:\s+t\d(?:\+\d)?)?\s*/\s*quartos?|quartos?\s*/\s*apartamento)\b",
            r"\b(?:private|shared|single|double|twin|student|short[- ]term)\s+rooms?\b",
            r"\brooms?\s+(?:for\s+rent|to\s+rent|to\s+let|available|in\s+(?:a\s+)?shared)\b",
        ]
    ),
    re.IGNORECASE,
)

# High-precision description patterns — intentionally avoids matching normal apartment
# bedroom descriptions like "o apartamento dispõe de um quarto mobilado" or
# "quarto de casal e quarto individual".
_DESC_ROOM_RE = re.compile(
    r"|".join(
        [
            r"^\s*(?:arrend[ao]-?se|alug[ao]-?se|arrendo|alugo|disponibiliza-?se)?\s*quartos?\s+(?:individual|individuais|partilhad[oa]s?|dupl[oa]s?|privad[oa]s?|mobilad[oa]s?\s+(?:em|num|para)|para\s+(?:arrendar|alugar|estudantes?|raparigas?|rapazes?|meninas?|senhoras?|jovens?)|em\s+(?:apartamento|casa|moradia|t\d)|num\s+(?:apartamento|t\d))\b",
            r"\b(?:arrend[ao]-?se|alug[ao]-?se|arrendo|alugo|arrendar|alugar|disponibiliza-?se)\s+(?:(?:1|um|uma|\d+)\s+)?quartos?\b",
            r"\b(?:arrendamento|aluguer)\s+de\s+(?:(?:1|um|uma|\d+)\s+)?quartos?\b",
            r"\bquartos?\s+(?:para\s+(?:arrendar|alugar)|partilhad[oa]s?|em\s+(?:apartamento|casa|moradia|t\d)|num\s+(?:apartamento|t\d))\b",
            r"\b\d*\s*quartos?\s+disponive(?:l|is)\b",
            r"\b(?:coliving|co-living)\b",
            r"\bresidencia\s+(?:estudantil|universitaria)\b",
            r"\b(?:room\s+for\s+rent|private\s+room\s+in|shared\s+room)\b",
        ]
    ),
    re.IGNORECASE,
)

_CASASAPO_APARTMENT_PREFIX_RE = re.compile(
    r"^\s*(?:apartamento|flat|estudio|loft|duplex|penthouse|cobertura|triplex|t\d)\b",
    re.IGNORECASE,
)

_CASASAPO_APARTMENT_URL_RE = re.compile(
    r"/(?:alugar|arrendar|comprar)-(?:apartamento|flat|estudio|loft|duplex|penthouse|cobertura|triplex)\b",
    re.IGNORECASE,
)


def is_room_listing(
    title: Optional[str] = None,
    description: Optional[str] = None,
    url: Optional[str] = None,
    property_type: Optional[str] = None,
    agency: Optional[str] = None,
) -> bool:
    """Return True when a rental listing is a room, student-residence room, coliving, or excluded agency."""
    if agency:
        agency_cf = agency.strip().casefold()
        if any(excluded in agency_cf for excluded in _EXCLUDED_RENTAL_AGENCIES):
            return True

    if property_type and property_type.strip().lower() in _ROOM_PROPERTY_TYPES:
        return True

    if url:
        url_cf = url.casefold()
        if _ROOM_URL_RE.search(url) or any(excluded in url_cf for excluded in _EXCLUDED_RENTAL_AGENCIES):
            return True

    if title:
        cleaned_title = _WHOLE_APARTMENT_BEDROOM_RE.sub(" ", strip_accents(title))
        if _TITLE_ROOM_RE.search(cleaned_title) or any(
            excluded in cleaned_title.casefold() for excluded in _EXCLUDED_RENTAL_AGENCIES
        ):
            return True

    if description:
        cleaned_desc = _WHOLE_APARTMENT_BEDROOM_RE.sub(" ", strip_accents(description))
        if _DESC_ROOM_RE.search(cleaned_desc) or any(
            excluded in cleaned_desc.casefold() for excluded in _EXCLUDED_RENTAL_AGENCIES
        ):
            return True

    return False


def is_casasapo_apartment_type(type_or_title: Optional[str], url: Optional[str] = None) -> bool:
    """Return True when a Casa Sapo listing represents an apartment-like unit.

    Casa Sapo cards expose the property category at the start of ``.property-type`` /
    title (e.g. ``"Apartamento T2"``, ``"Quarto T3"``, ``"Escritório"``, ``"Loja"``)
    and in the URL slug (``/alugar-apartamento-...`` vs ``/alugar-quarto-...``).
    """
    if type_or_title and type_or_title.strip():
        return bool(_CASASAPO_APARTMENT_PREFIX_RE.search(strip_accents(type_or_title)))
    if url:
        return bool(_CASASAPO_APARTMENT_URL_RE.search(url))
    return False
