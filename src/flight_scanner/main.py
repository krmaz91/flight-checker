from __future__ import annotations

import logging
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from .clients.amadeus import AmadeusClient
from .config import settings
from .routers.search import router as search_router
from .routers.culture import router as culture_router
from .routers.places import router as places_router
from .routers.ui import router as ui_router
from .routers.tuesdays import router as tuesdays_router
from .services.culture_service import CultureService
from .services.places_service import PlacesService
from .services.search_service import SearchService
from .storage.cache import SQLiteCache
from .utils.logging import new_request_id, set_request_id, setup_logging

logger = logging.getLogger(__name__)


def create_app() -> FastAPI:
    setup_logging()
    app = FastAPI(title="Flight Scanner")

    @app.middleware("http")
    async def request_id_middleware(request: Request, call_next):
        request_id = request.headers.get("x-request-id") or new_request_id()
        set_request_id(request_id)
        response = await call_next(request)
        response.headers["x-request-id"] = request_id
        return response

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
        logger.exception("Unhandled error")
        return JSONResponse(status_code=500, content={"detail": str(exc)})

    @app.exception_handler(ValueError)
    async def value_error_handler(request: Request, exc: ValueError):
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(RuntimeError)
    async def runtime_error_handler(request: Request, exc: RuntimeError):
        return JSONResponse(status_code=502, content={"detail": str(exc)})

    cache = SQLiteCache(settings.cache_db_path)
    client = AmadeusClient()
    places = PlacesService(client, cache)
    culture = CultureService()
    search = SearchService(client, places)

    app.state.cache = cache
    app.state.client = client
    app.state.places = places
    app.state.culture = culture
    app.state.search = search

    app.include_router(search_router)
    app.include_router(culture_router)
    app.include_router(places_router)
    app.include_router(ui_router)
    app.include_router(tuesdays_router)

    @app.on_event("shutdown")
    async def shutdown_event() -> None:
        await client.close()

    return app


app = create_app()
