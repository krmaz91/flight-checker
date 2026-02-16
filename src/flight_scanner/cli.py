from __future__ import annotations

import json
from datetime import date, time
from decimal import Decimal
from pathlib import Path
from typing import Optional

import anyio
import typer

from .clients.amadeus import AmadeusClient
from .models.api import CabinClass, SearchRequest, SortBy, TimeWindow
from .services.places_service import PlacesService
from .services.search_service import SearchService
from .storage.cache import SQLiteCache
from .config import settings
from .utils.logging import new_request_id, setup_logging

app = typer.Typer(help="Flight Scanner CLI")


def _format_duration(minutes: int) -> str:
    h = minutes // 60
    m = minutes % 60
    return f"{h}h {m}m"


def _print_table(rows: list[list[str]]) -> None:
    if not rows:
        typer.echo("No results")
        return
    col_widths = [max(len(row[i]) for row in rows) for i in range(len(rows[0]))]
    for row in rows:
        line = "  ".join(val.ljust(col_widths[i]) for i, val in enumerate(row))
        typer.echo(line)


@app.command()
def search(
    from_: str = typer.Option(..., "--from"),
    to: str = typer.Option(..., "--to"),
    depart: date = typer.Option(..., "--depart"),
    return_date: Optional[date] = typer.Option(None, "--return"),
    adults: int = typer.Option(1, "--adults"),
    currency: str = typer.Option("EUR", "--currency"),
    locale: str = typer.Option("nl-NL", "--locale"),
    market: str = typer.Option("NL", "--market"),
    max_price: Optional[Decimal] = typer.Option(None, "--max-price"),
    max_stops: Optional[int] = typer.Option(None, "--max-stops"),
    cabin: Optional[CabinClass] = typer.Option(None, "--cabin"),
    depart_after: Optional[time] = typer.Option(None, "--depart-after"),
    depart_before: Optional[time] = typer.Option(None, "--depart-before"),
    sort: SortBy = typer.Option(SortBy.price, "--sort"),
    json_out: Optional[Path] = typer.Option(None, "--json-out"),
):
    """Search flights from the CLI."""

    async def _run() -> None:
        setup_logging()
        new_request_id()
        cache = SQLiteCache(settings.cache_db_path)
        client = AmadeusClient()
        places = PlacesService(client, cache)
        service = SearchService(client, places)

        time_window = None
        if depart_after or depart_before:
            time_window = TimeWindow(after=depart_after, before=depart_before)

        req = SearchRequest(
            origin=from_,
            destination=to,
            depart_date=depart,
            return_date=return_date,
            adults=adults,
            currency=currency,
            locale=locale,
            market=market,
            max_price=max_price,
            max_stops=max_stops,
            time_window=time_window,
            cabin_class=cabin,
            sort_by=sort,
        )
        results = await service.search(req)

        if json_out:
            payload = [r.model_dump(mode="json") for r in results]
            json_out.write_text(json.dumps(payload, indent=2), encoding="utf-8")

        rows = [["Price", "Dep", "Arr", "Duration", "Stops", "Stop Names", "Carriers", "Agent"]]
        for item in results:
            carriers = ",".join(item.outbound.carriers)
            agents = ",".join(item.agents)
            price = f"{item.total_price} {item.currency}" if item.total_price else "-"
            stop_names = ",".join(item.outbound.stops) if item.outbound.stops else "-"
            rows.append(
                [
                    price,
                    item.outbound.dep_time.isoformat(timespec="minutes"),
                    item.outbound.arr_time.isoformat(timespec="minutes"),
                    _format_duration(item.outbound.duration_mins),
                    str(item.outbound.stops_count),
                    stop_names,
                    carriers,
                    agents,
                ]
            )
        _print_table(rows)
        await client.close()

    anyio.run(_run)


if __name__ == "__main__":
    app()
