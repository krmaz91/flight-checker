from __future__ import annotations

from fastapi import APIRouter, Request

from ..models.api import TuesdayRequest, TuesdayResponse
from ..utils.logging import get_request_id

router = APIRouter()


@router.post("/tuesdays", response_model=TuesdayResponse)
async def tuesdays(request: Request, payload: TuesdayRequest) -> TuesdayResponse:
    search_service = request.app.state.search
    results = await search_service.tuesday_prices(payload)
    request_id = get_request_id() or ""
    return TuesdayResponse(results=results, request_id=request_id)
