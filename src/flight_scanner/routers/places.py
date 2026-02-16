from __future__ import annotations

from fastapi import APIRouter, Request

router = APIRouter()


@router.get("/places/suggest")
async def suggest(request: Request, q: str):
    svc = request.app.state.places
    return await svc.suggest(q)
