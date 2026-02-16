from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any, List, Optional

from .view import ItineraryView, LegView


@dataclass
class ParsedOffers:
    offers: List[dict]
    carrier_dict: dict


def parse_offers_response(data: dict[str, Any]) -> ParsedOffers:
    offers = data.get("data") or []
    if not isinstance(offers, list):
        offers = []
    dictionaries = data.get("dictionaries") or {}
    carriers = dictionaries.get("carriers") or {}
    return ParsedOffers(offers=offers, carrier_dict=carriers)


def _parse_dt(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _parse_duration(iso: str) -> int:
    # ISO 8601 duration like PT6H30M
    if not iso or not iso.startswith("PT"):
        return 0
    iso = iso[2:]
    hours = 0
    minutes = 0
    if "H" in iso:
        h, iso = iso.split("H", 1)
        hours = int(h) if h else 0
    if "M" in iso:
        m = iso.split("M", 1)[0]
        minutes = int(m) if m else 0
    return hours * 60 + minutes


def _leg_from_itinerary(itin: dict, carrier_dict: dict) -> Optional[LegView]:
    segments = itin.get("segments") or []
    if not segments:
        return None
    first = segments[0]
    last = segments[-1]
    dep = first.get("departure", {})
    arr = last.get("arrival", {})

    dep_time = _parse_dt(dep.get("at"))
    arr_time = _parse_dt(arr.get("at"))

    carriers = []
    for seg in segments:
        code = seg.get("carrierCode")
        if not code:
            continue
        name = carrier_dict.get(code)
        label = name or code
        if label not in carriers:
            carriers.append(label)

    duration = itin.get("duration") or ""
    duration_mins = _parse_duration(duration)
    stops_count = max(len(segments) - 1, 0)
    stops = []
    if len(segments) > 1:
        for seg in segments[:-1]:
            arr = seg.get("arrival", {}) or {}
            code = arr.get("iataCode") or arr.get("iata")
            if code and code not in stops:
                stops.append(code)

    return LegView(
        dep_time=dep_time,
        arr_time=arr_time,
        duration_mins=duration_mins,
        stops_count=stops_count,
        carriers=carriers,
        stops=stops,
    )


def map_offers(parsed: ParsedOffers) -> List[ItineraryView]:
    results: List[ItineraryView] = []

    for offer in parsed.offers:
        price = offer.get("price", {})
        total = price.get("total")
        currency = price.get("currency")
        if total is None:
            continue

        itineraries = offer.get("itineraries") or []
        if not itineraries:
            continue

        outbound = _leg_from_itinerary(itineraries[0], parsed.carrier_dict)
        if not outbound:
            continue

        inbound = None
        if len(itineraries) > 1:
            inbound = _leg_from_itinerary(itineraries[1], parsed.carrier_dict)

        results.append(
            ItineraryView(
                total_price=Decimal(str(total)),
                currency=currency,
                outbound=outbound,
                inbound=inbound,
                agents=["Amadeus"],
                deeplink=None,
                raw_itinerary_id=str(offer.get("id") or ""),
            )
        )

    return results
