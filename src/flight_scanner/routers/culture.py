from __future__ import annotations

from fastapi import APIRouter, Request

router = APIRouter()


@router.get("/markets")
async def markets(request: Request, locale: str = "nl-NL"):
    svc = request.app.state.culture
    return await svc.markets(locale)


@router.get("/locales")
async def locales(request: Request):
    svc = request.app.state.culture
    return await svc.locales()


@router.get("/currencies")
async def currencies(request: Request):
    svc = request.app.state.culture
    return await svc.currencies()
