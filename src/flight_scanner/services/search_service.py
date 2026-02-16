from __future__ import annotations

import asyncio
import logging
from datetime import date, datetime, time, timedelta
from typing import List

from ..clients.amadeus import AmadeusClient
from ..models.amadeus import map_offers, parse_offers_response
from ..models.api import SearchRequest, SortBy, TuesdayRequest, TuesdayResult
from ..models.view import ItineraryView
from ..services.places_service import PlacesService

logger = logging.getLogger(__name__)


class SearchService:
    def __init__(self, client: AmadeusClient, places: PlacesService) -> None:
        self._client = client
        self._places = places

    async def search(self, req: SearchRequest) -> List[ItineraryView]:
        origin_iata = await self._places.resolve_iata(req.origin)
        destination_iata = await self._places.resolve_iata(req.destination)

        params: dict = {
            "originLocationCode": origin_iata,
            "destinationLocationCode": destination_iata,
            "departureDate": req.depart_date.isoformat(),
            "adults": req.adults,
        }
        if req.return_date:
            params["returnDate"] = req.return_date.isoformat()
        if req.children_ages:
            params["children"] = len(req.children_ages)
        if req.cabin_class:
            params["travelClass"] = req.cabin_class.value.upper()
        if req.currency:
            params["currencyCode"] = req.currency
        if req.max_price is not None:
            params["maxPrice"] = str(req.max_price)

        data = await self._client.flight_offers_search(params)
        parsed = parse_offers_response(data)
        itineraries = map_offers(parsed)
        itineraries = self._apply_filters(itineraries, req)
        itineraries = self._sort(itineraries, req.sort_by)
        return itineraries

    async def tuesday_prices(self, req: TuesdayRequest) -> List[TuesdayResult]:
        origin_iata = await self._places.resolve_iata(req.origin)
        destination_iata = await self._places.resolve_iata(req.destination)

        results: List[TuesdayResult] = []
        dates = self._tuesdays_in_year(req.year)
        today = date.today()

        for d in dates:
            if req.start_from_today and d < today:
                continue
            if req.limit and len(results) >= req.limit:
                break
            params: dict = {
                "originLocationCode": origin_iata,
                "destinationLocationCode": destination_iata,
                "departureDate": d.isoformat(),
                "adults": req.adults,
                "currencyCode": req.currency,
            }
            if req.return_days > 0:
                params["returnDate"] = (d + timedelta(days=req.return_days)).isoformat()
            if req.cabin_class:
                params["travelClass"] = req.cabin_class.value.upper()

            try:
                data = await self._client.flight_offers_search(params)
                parsed = parse_offers_response(data)
                itineraries = map_offers(parsed)
            except RuntimeError:
                itineraries = []

            # apply same filters as standard search
            temp_req = SearchRequest(
                origin=req.origin,
                destination=req.destination,
                depart_date=d,
                return_date=(d + timedelta(days=req.return_days)) if req.return_days > 0 else None,
                adults=req.adults,
                cabin_class=req.cabin_class,
                currency=req.currency,
                max_stops=req.max_stops,
                time_window=req.time_window,
                airlines_include=req.airlines_include,
                airlines_exclude=req.airlines_exclude,
                sort_by=SortBy.price,
            )
            itineraries = self._apply_filters(itineraries, temp_req)

            if itineraries:
                min_price = min((i.total_price for i in itineraries if i.total_price), default=None)
                offers_count = len(itineraries)
            else:
                min_price = None
                offers_count = 0

            results.append(
                TuesdayResult(
                    date=d,
                    min_price=min_price,
                    currency=req.currency,
                    offers_count=offers_count,
                )
            )

            # gentle pacing to avoid rate limits
            await asyncio.sleep(0.2)

        return results

    async def tuesday_price_for_date(self, req: TuesdayRequest, d: date) -> TuesdayResult:
        origin_iata = await self._places.resolve_iata(req.origin)
        destination_iata = await self._places.resolve_iata(req.destination)

        params: dict = {
            "originLocationCode": origin_iata,
            "destinationLocationCode": destination_iata,
            "departureDate": d.isoformat(),
            "adults": req.adults,
            "currencyCode": req.currency,
        }
        if req.return_days > 0:
            params["returnDate"] = (d + timedelta(days=req.return_days)).isoformat()
        if req.cabin_class:
            params["travelClass"] = req.cabin_class.value.upper()

        try:
            data = await self._client.flight_offers_search(params)
            parsed = parse_offers_response(data)
            itineraries = map_offers(parsed)
        except RuntimeError:
            itineraries = []

        temp_req = SearchRequest(
            origin=req.origin,
            destination=req.destination,
            depart_date=d,
            return_date=(d + timedelta(days=req.return_days)) if req.return_days > 0 else None,
            adults=req.adults,
            cabin_class=req.cabin_class,
            currency=req.currency,
            max_stops=req.max_stops,
            time_window=req.time_window,
            airlines_include=req.airlines_include,
            airlines_exclude=req.airlines_exclude,
            sort_by=SortBy.price,
        )
        itineraries = self._apply_filters(itineraries, temp_req)

        if itineraries:
            min_price = min((i.total_price for i in itineraries if i.total_price), default=None)
            offers_count = len(itineraries)
        else:
            min_price = None
            offers_count = 0

        return TuesdayResult(
            date=d,
            min_price=min_price,
            currency=req.currency,
            offers_count=offers_count,
        )

    def _apply_filters(self, items: List[ItineraryView], req: SearchRequest) -> List[ItineraryView]:
        filtered: List[ItineraryView] = []
        for item in items:
            if req.max_price is not None and item.total_price is not None:
                if item.total_price > req.max_price:
                    continue
            if req.max_stops is not None:
                if item.outbound.stops_count > req.max_stops:
                    continue
                if item.inbound and item.inbound.stops_count > req.max_stops:
                    continue
            if req.time_window:
                if not self._within_time_window(item.outbound.dep_time, req.time_window):
                    continue
            if req.airlines_include:
                if not self._match_airlines(item, req.airlines_include):
                    continue
            if req.airlines_exclude:
                if self._match_airlines(item, req.airlines_exclude):
                    continue
            filtered.append(item)
        return filtered

    def _within_time_window(self, dep_time: datetime, window) -> bool:
        after: time | None = window.after
        before: time | None = window.before
        t = dep_time.time()
        if after and t < after:
            return False
        if before and t > before:
            return False
        return True

    def _match_airlines(self, item: ItineraryView, airlines: List[str]) -> bool:
        carriers = [c.lower() for c in item.outbound.carriers]
        if item.inbound:
            carriers += [c.lower() for c in item.inbound.carriers]
        for airline in airlines:
            token = airline.lower()
            if any(token in c for c in carriers):
                return True
        return False

    def _sort(self, items: List[ItineraryView], sort_by: SortBy) -> List[ItineraryView]:
        if sort_by == SortBy.price:
            return sorted(items, key=lambda x: x.total_price or 10**18)
        if sort_by == SortBy.duration:
            return sorted(
                items,
                key=lambda x: x.outbound.duration_mins + (x.inbound.duration_mins if x.inbound else 0),
            )
        if sort_by == SortBy.departure:
            return sorted(items, key=lambda x: x.outbound.dep_time)
        return items

    def _tuesdays_in_year(self, year: int) -> List[date]:
        d = date(year, 1, 1)
        # 0=Mon, 1=Tue
        while d.weekday() != 1:
            d += timedelta(days=1)
        dates: List[date] = []
        while d.year == year:
            dates.append(d)
            d += timedelta(days=7)
        return dates
