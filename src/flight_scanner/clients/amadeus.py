from __future__ import annotations

import logging
import time
from typing import Any, Optional

import httpx

from ..config import settings
from ..utils.logging import get_request_id

logger = logging.getLogger(__name__)


class AmadeusClient:
    def __init__(self) -> None:
        self._client = httpx.AsyncClient(
            base_url=settings.base_url,
            timeout=settings.request_timeout_s,
            headers={"accept": "application/json"},
        )
        self._token: Optional[str] = None
        self._token_expiry: float = 0.0

    async def close(self) -> None:
        await self._client.aclose()

    async def _get_token(self) -> str:
        now = time.time()
        if self._token and now < self._token_expiry - 60:
            return self._token

        resp = await self._client.post(
            "/v1/security/oauth2/token",
            data={
                "grant_type": "client_credentials",
                "client_id": settings.amadeus_client_id,
                "client_secret": settings.amadeus_client_secret,
            },
            headers={"content-type": "application/x-www-form-urlencoded"},
        )
        logger.info(
            "amadeus.token_response",
            extra={"request_id": get_request_id(), "status": resp.status_code},
        )
        if resp.status_code >= 400:
            raise RuntimeError(f"Amadeus auth error {resp.status_code}: {resp.text}")
        data = resp.json()
        self._token = data.get("access_token")
        expires_in = data.get("expires_in", 1800)
        self._token_expiry = now + int(expires_in)
        if not self._token:
            raise RuntimeError("Missing access_token in Amadeus response")
        return self._token

    async def flight_offers_search(self, params: dict[str, Any]) -> dict[str, Any]:
        token = await self._get_token()
        resp = await self._client.get(
            "/v2/shopping/flight-offers",
            params=params,
            headers={"authorization": f"Bearer {token}"},
        )
        logger.info(
            "amadeus.flight_offers_response",
            extra={"request_id": get_request_id(), "status": resp.status_code},
        )
        if resp.status_code >= 400:
            raise RuntimeError(
                f"Amadeus flight offers error {resp.status_code}: {resp.text}"
            )
        return resp.json()

    async def locations(self, keyword: str) -> dict[str, Any]:
        token = await self._get_token()
        resp = await self._client.get(
            "/v1/reference-data/locations",
            params={"keyword": keyword, "subType": "AIRPORT,CITY"},
            headers={"authorization": f"Bearer {token}"},
        )
        logger.info(
            "amadeus.locations_response",
            extra={"request_id": get_request_id(), "status": resp.status_code},
        )
        if resp.status_code >= 400:
            raise RuntimeError(f"Amadeus locations error {resp.status_code}: {resp.text}")
        return resp.json()
