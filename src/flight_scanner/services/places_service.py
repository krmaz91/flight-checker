from __future__ import annotations

import logging
from typing import Any

from ..clients.amadeus import AmadeusClient
from ..config import settings
from ..storage.cache import SQLiteCache

logger = logging.getLogger(__name__)


class PlacesService:
    def __init__(self, client: AmadeusClient, cache: SQLiteCache) -> None:
        self._client = client
        self._cache = cache

    async def suggest(self, query: str) -> dict[str, Any]:
        cache_key = f"locations:{query.lower()}"
        cached = self._cache.get(cache_key)
        if cached:
            return cached
        data = await self._client.locations(keyword=query)
        self._cache.set(cache_key, data, settings.cache_ttl_seconds)
        return data

    async def resolve_iata(self, query: str) -> str:
        q = query.strip()
        if len(q) == 3 and q.isalpha():
            return q.upper()

        data = await self.suggest(q)
        items = data.get("data") or []
        if not items:
            raise ValueError(
                "Location not found. Use a 3-letter IATA code (e.g., AMS, DXB)."
            )
        best = items[0]
        code = best.get("iataCode") or best.get("iata")
        if not code:
            raise ValueError(
                "Location not found. Use a 3-letter IATA code (e.g., AMS, DXB)."
            )
        return str(code).upper()

    async def resolve_location(self, query: str) -> dict[str, str]:
        q = query.strip()
        if len(q) == 3 and q.isalpha():
            return {"iata": q.upper(), "country": "", "name": ""}
        data = await self.suggest(q)
        items = data.get("data") or []
        if not items:
            raise ValueError(
                "Location not found. Use a 3-letter IATA code (e.g., AMS, MCT)."
            )
        query_upper = q.upper()
        best = items[0]
        for item in items:
            if str(item.get("iataCode") or "").upper() == query_upper:
                best = item
                break
        return {
            "iata": str(best.get("iataCode") or best.get("iata") or query_upper),
            "country": str(best.get("address", {}).get("countryCode") or ""),
            "name": str(best.get("name") or ""),
        }
