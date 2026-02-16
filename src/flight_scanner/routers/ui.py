from __future__ import annotations

from datetime import date, time
from io import BytesIO
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, StreamingResponse
import httpx
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Image

from ..models.api import (
    CabinClass,
    SearchRequest,
    SortBy,
    TimeWindow,
    TuesdayRequest,
    TuesdayResult,
)
from ..utils.logging import get_request_id

router = APIRouter()
_flag_cache: dict[str, bytes] = {}


async def _get_flag_png(country_code: str) -> bytes | None:
    if not country_code:
        return None
    code = country_code.lower()
    if code in _flag_cache:
        return _flag_cache[code]
    url = f"https://flagcdn.com/w40/{code}.png"
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.get(url)
        if resp.status_code >= 400:
            return None
        _flag_cache[code] = resp.content
        return resp.content


def _parse_date(value: str | None) -> Optional[date]:
    if not value:
        return None
    return date.fromisoformat(value)


def _parse_time(value: str | None) -> Optional[time]:
    if not value:
        return None
    return time.fromisoformat(value)


def _parse_decimal(value: str | None) -> Optional[Decimal]:
    if not value:
        return None
    return Decimal(value)


@router.get("/", response_class=HTMLResponse)
async def home() -> str:
    return """<!doctype html>
<html lang="nl">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Flight Scanner</title>
  <style>
    :root { --bg:#f4f1ec; --ink:#1b1b1b; --accent:#0b6b5e; --card:#fff; --muted:#666; }
    body { margin:0; font-family: 'Georgia', 'Times New Roman', serif; background: var(--bg); color: var(--ink); }
    .wrap { max-width: 980px; margin: 48px auto; padding: 0 20px; }
    .hero { background: linear-gradient(135deg, #f9efe3, #e6f0ed); border: 1px solid #e0d6c9; padding: 28px; border-radius: 14px; }
    h1 { margin: 0 0 8px; font-size: 32px; letter-spacing: 0.5px; }
    p { margin: 0 0 18px; color: var(--muted); }
    .tabs { display: flex; gap: 10px; margin-bottom: 16px; }
    .tab { padding: 8px 12px; border: 1px solid #d9d2c7; border-radius: 8px; text-decoration: none; color: var(--ink); background: #fff; }
    .tab.active { background: var(--accent); color: #fff; border-color: var(--accent); }
    form { display: grid; grid-template-columns: repeat(2, 1fr); gap: 14px; }
    label { font-size: 13px; color: var(--muted); display:block; margin-bottom:6px; }
    input, select { width: 100%; padding: 10px 12px; border: 1px solid #d9d2c7; border-radius: 8px; font-size: 14px; background: var(--card); }
    .full { grid-column: 1 / -1; }
    .actions { display:flex; gap: 10px; align-items: center; }
    button { background: var(--accent); color: #fff; border: none; padding: 12px 16px; border-radius: 8px; font-size: 14px; cursor: pointer; }
    .hint { font-size: 12px; color: var(--muted); }
    @media (max-width: 760px) { form { grid-template-columns: 1fr; } }
  </style>
</head>
<body>
  <div class="wrap">
    <div class="hero">
      <h1>Flight Scanner</h1>
      <p>Vul je route en datum in. Je krijgt een overzicht van beschikbare vluchten.</p>
      <div class="tabs">
        <a class="tab active" href="/">Zoeken</a>
        <a class="tab" href="/tuesdays">Dinsdagen (jaar)</a>
      </div>
      <form method="post" action="/ui/search">
        <div>
          <label>Van</label>
          <input name="origin" placeholder="Amsterdam of AMS" required />
        </div>
        <div>
          <label>Naar</label>
          <input name="destination" placeholder="Dubai of DXB" required />
        </div>
        <div>
          <label>Vertrekdatum</label>
          <input type="date" name="depart_date" required />
        </div>
        <div>
          <label>Retourdatum</label>
          <input type="date" name="return_date" />
        </div>
        <div>
          <label>Volwassenen</label>
          <input type="number" name="adults" min="1" max="9" value="1" />
        </div>
        <div>
          <label>Cabin</label>
          <select name="cabin_class">
            <option value="">Any</option>
            <option value="economy">Economy</option>
            <option value="premium_economy">Premium Economy</option>
            <option value="business">Business</option>
            <option value="first">First</option>
          </select>
        </div>
        <div>
          <label>Valuta</label>
          <input name="currency" value="EUR" />
        </div>
        <div>
          <label>Locale</label>
          <input name="locale" value="nl-NL" />
        </div>
        <div>
          <label>Market</label>
          <input name="market" value="NL" />
        </div>
        <div>
          <label>Max prijs</label>
          <input name="max_price" placeholder="bijv. 500" />
        </div>
        <div>
          <label>Max stops</label>
          <input type="number" name="max_stops" min="0" max="4" />
        </div>
        <div>
          <label>Vertrek na</label>
          <input type="time" name="depart_after" />
        </div>
        <div>
          <label>Vertrek voor</label>
          <input type="time" name="depart_before" />
        </div>
        <div>
          <label>Sorteren op</label>
          <select name="sort_by">
            <option value="price">Prijs</option>
            <option value="duration">Duur</option>
            <option value="departure">Vertrek</option>
          </select>
        </div>
        <div class="full actions">
          <button type="submit">Zoek vluchten</button>
          <span class="hint">Gebruik IATA code of plaatsnaam</span>
        </div>
      </form>
    </div>
  </div>
</body>
</html>"""


@router.post("/ui/search", response_class=HTMLResponse)
async def ui_search(request: Request) -> str:
    form = await request.form()

    time_window = None
    depart_after = _parse_time(form.get("depart_after"))
    depart_before = _parse_time(form.get("depart_before"))
    if depart_after or depart_before:
        time_window = TimeWindow(after=depart_after, before=depart_before)

    cabin_value = form.get("cabin_class") or None
    cabin_class = CabinClass(cabin_value) if cabin_value else None

    req = SearchRequest(
        origin=str(form.get("origin")),
        destination=str(form.get("destination")),
        depart_date=_parse_date(form.get("depart_date")) or date.today(),
        return_date=_parse_date(form.get("return_date")),
        adults=int(form.get("adults") or 1),
        currency=str(form.get("currency") or "EUR"),
        locale=str(form.get("locale") or "nl-NL"),
        market=str(form.get("market") or "NL"),
        max_price=_parse_decimal(form.get("max_price")),
        max_stops=int(form.get("max_stops")) if form.get("max_stops") else None,
        cabin_class=cabin_class,
        time_window=time_window,
        sort_by=SortBy(str(form.get("sort_by") or "price")),
    )

    search_service = request.app.state.search
    results = await search_service.search(req)
    request_id = get_request_id() or ""

    rows = []
    for item in results:
        carriers = ", ".join(item.outbound.carriers)
        agents = ", ".join(item.agents)
        stops = ", ".join(item.outbound.stops) if item.outbound.stops else "-"
        price = f"{item.total_price} {item.currency}" if item.total_price else "-"
        duration = f"{item.outbound.duration_mins // 60}h {item.outbound.duration_mins % 60}m"
        rows.append(
            f"<tr><td>{price}</td>"
            f"<td>{item.outbound.dep_time.isoformat(timespec='minutes')}</td>"
            f"<td>{item.outbound.arr_time.isoformat(timespec='minutes')}</td>"
            f"<td>{duration}</td>"
            f"<td>{item.outbound.stops_count}</td>"
            f"<td>{stops}</td>"
            f"<td>{carriers}</td>"
            f"<td>{agents}</td>"
            f"<td>{item.deeplink or ''}</td></tr>"
        )

    export_link = (
        f"/ui/tuesdays/export?origin={req.origin}&destination={req.destination}"
        f"&year={req.year}&return_days={req.return_days}&adults={req.adults}"
        f"&cabin_class={req.cabin_class.value if req.cabin_class else 'economy'}"
        f"&currency={req.currency}"
    )

    export_link = (
        f"/ui/tuesdays/export?origin={req.origin}&destination={req.destination}"
        f"&year={req.year}&return_days={req.return_days}&adults={req.adults}"
        f"&cabin_class={req.cabin_class.value if req.cabin_class else 'economy'}"
        f"&currency={req.currency}"
    )

    body = """<!doctype html>
<html lang="nl">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Flight Scanner Results</title>
  <style>
    :root { --bg:#f4f1ec; --ink:#1b1b1b; --card:#fff; --muted:#666; }
    body { margin:0; font-family: 'Georgia', 'Times New Roman', serif; background: var(--bg); color: var(--ink); }
    .wrap { max-width: 1100px; margin: 32px auto; padding: 0 20px; }
    a { color: #0b6b5e; }
    table { width: 100%; border-collapse: collapse; background: var(--card); }
    th, td { padding: 10px 12px; border-bottom: 1px solid #eee; text-align: left; font-size: 14px; }
    th { background: #f8f5f0; }
    .meta { margin-bottom: 12px; color: var(--muted); }
  </style>
</head>
<body>
  <div class="wrap">
    <div class="meta">Request ID: __REQUEST_ID__ • <a href="/">Nieuwe zoekopdracht</a></div>
    <table>
      <thead>
        <tr>
          <th>Price</th><th>Dep</th><th>Arr</th><th>Duration</th><th>Stops</th><th>Stop Names</th><th>Carriers</th><th>Agent</th><th>Deeplink</th>
        </tr>
      </thead>
      <tbody>
        __ROWS__
      </tbody>
    </table>
  </div>
</body>
</html>"""

    return body.replace("__REQUEST_ID__", request_id).replace(
        "__ROWS__", "\n".join(rows) or "<tr><td colspan='9'>Geen resultaten</td></tr>"
    )


@router.get("/tuesdays", response_class=HTMLResponse)
async def tuesdays_form() -> str:
    return """<!doctype html>
<html lang="nl">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Dinsdagen Overzicht</title>
  <style>
    :root { --bg:#f4f1ec; --ink:#1b1b1b; --accent:#0b6b5e; --card:#fff; --muted:#666; }
    body { margin:0; font-family: 'Georgia', 'Times New Roman', serif; background: var(--bg); color: var(--ink); }
    .wrap { max-width: 980px; margin: 48px auto; padding: 0 20px; }
    .hero { background: linear-gradient(135deg, #f9efe3, #e6f0ed); border: 1px solid #e0d6c9; padding: 28px; border-radius: 14px; }
    h1 { margin: 0 0 8px; font-size: 32px; letter-spacing: 0.5px; }
    p { margin: 0 0 18px; color: var(--muted); }
    .tabs { display: flex; gap: 10px; margin-bottom: 16px; }
    .tab { padding: 8px 12px; border: 1px solid #d9d2c7; border-radius: 8px; text-decoration: none; color: var(--ink); background: #fff; }
    .tab.active { background: var(--accent); color: #fff; border-color: var(--accent); }
    form { display: grid; grid-template-columns: repeat(2, 1fr); gap: 14px; }
    label { font-size: 13px; color: var(--muted); display:block; margin-bottom:6px; }
    input, select { width: 100%; padding: 10px 12px; border: 1px solid #d9d2c7; border-radius: 8px; font-size: 14px; background: var(--card); }
    .full { grid-column: 1 / -1; }
    button { background: var(--accent); color: #fff; border: none; padding: 12px 16px; border-radius: 8px; font-size: 14px; cursor: pointer; }
  </style>
</head>
<body>
  <div class="wrap">
    <div class="hero">
      <h1>Dinsdagen Overzicht</h1>
      <p>Bekijk de goedkoopste prijs voor elke dinsdag in een heel jaar.</p>
      <div class="tabs">
        <a class="tab" href="/">Zoeken</a>
        <a class="tab active" href="/tuesdays">Dinsdagen (jaar)</a>
      </div>
      <form method="post" action="/ui/tuesdays">
        <div>
          <label>Van (IATA)</label>
          <input name="origin" placeholder="AMS" value="AMS" required />
        </div>
        <div>
          <label>Naar (IATA)</label>
          <input name="destination" placeholder="MCT" value="MCT" required />
        </div>
        <div>
          <label>Jaar</label>
          <input type="number" name="year" value="2026" min="2024" max="2035" required />
        </div>
        <div>
          <label>Retour na (dagen)</label>
          <input type="number" name="return_days" value="7" min="0" max="60" />
        </div>
        <div>
          <label>Volwassenen</label>
          <input type="number" name="adults" min="1" max="9" value="1" />
        </div>
        <div>
          <label>Cabin</label>
          <select name="cabin_class">
            <option value="economy">Economy</option>
            <option value="premium_economy">Premium Economy</option>
            <option value="business">Business</option>
            <option value="first">First</option>
          </select>
        </div>
        <div>
          <label>Valuta</label>
          <input name="currency" value="EUR" />
        </div>
        <div class="full">
          <button type="submit">Toon dinsdagen</button>
        </div>
      </form>
    </div>
  </div>
</body>
</html>"""


@router.post("/ui/tuesdays", response_class=HTMLResponse)
async def tuesdays_view(request: Request) -> str:
    form = await request.form()

    req = TuesdayRequest(
        origin=str(form.get("origin")),
        destination=str(form.get("destination")),
        year=int(form.get("year") or 2026),
        return_days=int(form.get("return_days") or 7),
        adults=int(form.get("adults") or 1),
        cabin_class=CabinClass(str(form.get("cabin_class") or "economy")),
        currency=str(form.get("currency") or "EUR"),
    )

    search_service = request.app.state.search
    # Only fetch first 10 Tuesdays from today; others are on-demand via click
    req.limit = 10
    req.start_from_today = True
    results = await search_service.tuesday_prices(req)
    request_id = get_request_id() or ""

    places = request.app.state.places
    try:
        origin_loc = await places.resolve_location(req.origin)
        dest_loc = await places.resolve_location(req.destination)
        origin_iata = origin_loc.get("iata", req.origin.upper())
        dest_iata = dest_loc.get("iata", req.destination.upper())
        origin_cc = origin_loc.get("country", "").lower()
        dest_cc = dest_loc.get("country", "").lower()
    except ValueError:
        origin_iata = req.origin.upper()
        dest_iata = req.destination.upper()
        origin_cc = ""
        dest_cc = ""
    flags_html = (
        f"<img src='https://flagcdn.com/24x18/{origin_cc}.png' alt='{origin_cc}' /> "
        f"<img src='https://flagcdn.com/24x18/{dest_cc}.png' alt='{dest_cc}' />"
        if origin_cc and dest_cc
        else "-"
    )

    rows = []
    for r in results:
        price = f"{r.min_price} {r.currency}" if r.min_price else "-"
        rows.append(
            f"<tr><td>{r.date.isoformat()}</td><td>{origin_iata}</td><td>{dest_iata}</td>"
            f"<td>{flags_html}</td><td>{price}</td><td>{r.offers_count}</td><td>-</td></tr>"
        )

    # Build remaining Tuesdays list with "Check" links
    export_link = (
        f"/ui/tuesdays/export?origin={req.origin}&destination={req.destination}"
        f"&year={req.year}&return_days={req.return_days}&adults={req.adults}"
        f"&cabin_class={req.cabin_class.value if req.cabin_class else 'economy'}"
        f"&currency={req.currency}"
    )

    remaining_rows = []
    dates = search_service._tuesdays_in_year(req.year)
    today = date.today()
    upcoming = [d for d in dates if d >= today]
    remaining = upcoming[10:]
    for d in remaining:
        link = (
            f"/ui/tuesdays/date?date={d.isoformat()}&origin={req.origin}&destination={req.destination}"
            f"&return_days={req.return_days}&adults={req.adults}"
            f"&cabin_class={req.cabin_class.value if req.cabin_class else 'economy'}"
            f"&currency={req.currency}"
        )
        remaining_rows.append(
            f"<tr><td>{d.isoformat()}</td><td>{origin_iata}</td><td>{dest_iata}</td>"
            f"<td>{flags_html}</td><td>-</td><td>-</td><td><a href=\"{link}\">Check price</a></td></tr>"
        )

    body = """<!doctype html>
<html lang="nl">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Dinsdagen Overzicht</title>
  <style>
    :root { --bg:#f4f1ec; --ink:#1b1b1b; --card:#fff; --muted:#666; }
    body { margin:0; font-family: 'Georgia', 'Times New Roman', serif; background: var(--bg); color: var(--ink); }
    .wrap { max-width: 980px; margin: 32px auto; padding: 0 20px; }
    a { color: #0b6b5e; }
    table { width: 100%; border-collapse: collapse; background: var(--card); }
    th, td { padding: 10px 12px; border-bottom: 1px solid #eee; text-align: left; font-size: 14px; }
    th { background: #f8f5f0; }
    .meta { margin-bottom: 12px; color: var(--muted); }
  </style>
</head>
<body>
  <div class="wrap">
    <div class="meta">Request ID: __REQUEST_ID__ • <a href="/tuesdays">Nieuwe zoekopdracht</a></div>
    <div class="meta"><a href="__EXPORT__">Export PDF</a> (first 10 priced + remaining empty)</div>
    <table>
      <thead>
        <tr><th>Date (Tuesday)</th><th>Dep</th><th>Arr</th><th>Flags</th><th>Min Price</th><th>Offers</th><th>Action</th></tr>
      </thead>
      <tbody>
        __ROWS__
      </tbody>
    </table>
  </div>
</body>
</html>"""

    all_rows = rows + remaining_rows
    return (
        body.replace("__REQUEST_ID__", request_id)
        .replace("__ROWS__", "\n".join(all_rows) or "<tr><td colspan='7'>Geen resultaten</td></tr>")
        .replace("__EXPORT__", export_link)
    )


@router.get("/ui/tuesdays/date", response_class=HTMLResponse)
async def tuesday_single(request: Request) -> str:
    q = request.query_params
    req = TuesdayRequest(
        origin=str(q.get("origin")),
        destination=str(q.get("destination")),
        year=int(q.get("date").split("-")[0]),
        return_days=int(q.get("return_days") or 7),
        adults=int(q.get("adults") or 1),
        cabin_class=CabinClass(str(q.get("cabin_class") or "economy")),
        currency=str(q.get("currency") or "EUR"),
    )
    d = date.fromisoformat(str(q.get("date")))
    search_service = request.app.state.search
    result = await search_service.tuesday_price_for_date(req, d)
    request_id = get_request_id() or ""

    places = request.app.state.places
    try:
        origin_loc = await places.resolve_location(req.origin)
        dest_loc = await places.resolve_location(req.destination)
        origin_iata = origin_loc.get("iata", req.origin.upper())
        dest_iata = dest_loc.get("iata", req.destination.upper())
        origin_cc = origin_loc.get("country", "").lower()
        dest_cc = dest_loc.get("country", "").lower()
    except ValueError:
        origin_iata = req.origin.upper()
        dest_iata = req.destination.upper()
        origin_cc = ""
        dest_cc = ""
    flags_html = (
        f"<img src='https://flagcdn.com/24x18/{origin_cc}.png' alt='{origin_cc}' /> "
        f"<img src='https://flagcdn.com/24x18/{dest_cc}.png' alt='{dest_cc}' />"
        if origin_cc and dest_cc
        else "-"
    )

    price = f"{result.min_price} {result.currency}" if result.min_price else "-"
    body = """<!doctype html>
<html lang="nl">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Dinsdag Detail</title>
  <style>
    :root { --bg:#f4f1ec; --ink:#1b1b1b; --card:#fff; --muted:#666; }
    body { margin:0; font-family: 'Georgia', 'Times New Roman', serif; background: var(--bg); color: var(--ink); }
    .wrap { max-width: 720px; margin: 32px auto; padding: 0 20px; }
    a { color: #0b6b5e; }
    table { width: 100%; border-collapse: collapse; background: var(--card); }
    th, td { padding: 10px 12px; border-bottom: 1px solid #eee; text-align: left; font-size: 14px; }
    th { background: #f8f5f0; }
    .meta { margin-bottom: 12px; color: var(--muted); }
  </style>
</head>
<body>
  <div class="wrap">
    <div class="meta">Request ID: __REQUEST_ID__ • <a href="/tuesdays">Terug</a></div>
    <table>
      <thead>
        <tr><th>Date</th><th>Dep</th><th>Arr</th><th>Flags</th><th>Min Price</th><th>Offers</th></tr>
      </thead>
      <tbody>
        <tr><td>__DATE__</td><td>__DEP__</td><td>__ARR__</td><td>__FLAGS__</td><td>__PRICE__</td><td>__OFFERS__</td></tr>
      </tbody>
    </table>
  </div>
</body>
</html>"""
    return (
        body.replace("__REQUEST_ID__", request_id)
        .replace("__DATE__", result.date.isoformat())
        .replace("__DEP__", origin_iata)
        .replace("__ARR__", dest_iata)
        .replace("__FLAGS__", flags_html)
        .replace("__PRICE__", price)
        .replace("__OFFERS__", str(result.offers_count))
    )


@router.get("/ui/tuesdays/export")
async def tuesdays_export(request: Request):
    q = request.query_params
    req = TuesdayRequest(
        origin=str(q.get("origin")),
        destination=str(q.get("destination")),
        year=int(q.get("year") or 2026),
        return_days=int(q.get("return_days") or 7),
        adults=int(q.get("adults") or 1),
        cabin_class=CabinClass(str(q.get("cabin_class") or "economy")),
        currency=str(q.get("currency") or "EUR"),
    )

    fetch_all = str(q.get("fetch_all") or "0") == "1"
    search_service = request.app.state.search
    req.limit = None if fetch_all else 10
    req.start_from_today = True
    results = await search_service.tuesday_prices(req)

    # If not fetching all, fill remaining dates with blanks
    if not fetch_all:
        dates = search_service._tuesdays_in_year(req.year)
        today = date.today()
        upcoming = [d for d in dates if d >= today]
        remaining = upcoming[10:]
        for d in remaining:
            results.append(
                TuesdayResult(
                    date=d,
                    min_price=None,
                    currency=req.currency,
                    offers_count=0,
                )
            )

    places = request.app.state.places
    try:
        origin_loc = await places.resolve_location(req.origin)
        dest_loc = await places.resolve_location(req.destination)
        origin_iata = origin_loc.get("iata", req.origin.upper())
        dest_iata = dest_loc.get("iata", req.destination.upper())
        origin_cc = origin_loc.get("country", "")
        dest_cc = dest_loc.get("country", "")
    except ValueError:
        origin_iata = req.origin.upper()
        dest_iata = req.destination.upper()
        origin_cc = ""
        dest_cc = ""

    origin_flag = await _get_flag_png(origin_cc)
    dest_flag = await _get_flag_png(dest_cc)

    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4)
    data = [
        ["Date", "Dep", "Arr", "Flags", "Min Price", "Offers"],
    ]

    for r in results:
        price = f"{r.min_price} {r.currency}" if r.min_price else "-"
        flags_cell = []
        if origin_flag:
            flags_cell.append(Image(BytesIO(origin_flag), width=20, height=14))
        if dest_flag:
            flags_cell.append(Image(BytesIO(dest_flag), width=20, height=14))
        data.append([r.date.isoformat(), origin_iata, dest_iata, flags_cell, price, str(r.offers_count)])

    table = Table(data, colWidths=[80, 45, 45, 60, 80, 50])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f8f5f0")),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ALIGN", (0, 0), (-1, 0), "LEFT"),
            ]
        )
    )
    doc.build([table])
    buffer.seek(0)
    headers = {
        "Content-Disposition": "attachment; filename=tuesdays.pdf",
    }
    return StreamingResponse(buffer, media_type="application/pdf", headers=headers)
