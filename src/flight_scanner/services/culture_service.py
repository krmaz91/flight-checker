from __future__ import annotations

from typing import Any


class CultureService:
    def __init__(self) -> None:
        pass

    async def markets(self, locale: str) -> dict[str, Any]:
        # Aviationstack doesn't provide culture endpoints; return defaults
        return {"markets": ["NL", "US", "GB", "DE"], "locale": locale}

    async def locales(self) -> dict[str, Any]:
        return {"locales": ["nl-NL", "en-US", "en-GB", "de-DE"]}

    async def currencies(self) -> dict[str, Any]:
        return {"currencies": ["EUR", "USD", "GBP"]}
