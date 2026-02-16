from __future__ import annotations

from fastapi import APIRouter, Request

from ..models.api import SearchRequest, SearchResponse
from ..utils.logging import get_request_id

router = APIRouter()


@router.post("/search", response_model=SearchResponse)
async def search(request: Request, payload: SearchRequest) -> SearchResponse:
    search_service = request.app.state.search
    results = await search_service.search(payload)
    request_id = get_request_id() or ""
    return SearchResponse(results=results, request_id=request_id)
