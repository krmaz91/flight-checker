# Flight Scanner (Amadeus)

Flight Scanner is a minimal, production-style Amadeus client that exposes:
- A REST API (FastAPI)
- A CLI (Typer)

It uses Amadeus Self-Service APIs to fetch flight offers (fares + itineraries).

## Requirements
- Python 3.11+
- Amadeus API key + secret

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Set the Amadeus credentials (test environment by default):

```bash
export AMADEUS_CLIENT_ID="..."
export AMADEUS_CLIENT_SECRET="..."
```

Optional: use production base URL:

```bash
export AMADEUS_BASE_URL="https://api.amadeus.com"
```

Optional cache DB location:

```bash
export CACHE_DB_PATH="./cache.sqlite3"
```

## Run the API

```bash
uvicorn flight_scanner.main:app --reload --app-dir /Users/karimelhasnaoui/Desktop/vluchtscanner/src
```

Open the simple web form at:
- http://127.0.0.1:8000/

## Run the CLI

```bash
flight-scan search --from AMS --to DXB --depart 2026-06-01 \
  --adults 1 --currency EUR --sort price
```

## API Endpoints

- `POST /search` - Same payload as CLI
- `POST /tuesdays` - Cheapest price for every Tuesday in a year
- `GET /markets` - Static defaults
- `GET /locales` - Static defaults
- `GET /currencies` - Static defaults
- `GET /places/suggest?q=...` - Amadeus locations search

## Search Request (JSON)

```json
{
  "origin": "AMS",
  "destination": "DXB",
  "depart_date": "2026-06-01",
  "return_date": "2026-06-10",
  "adults": 1,
  "children_ages": [],
  "cabin_class": "economy",
  "market": "NL",
  "locale": "nl-NL",
  "currency": "EUR",
  "max_price": 900,
  "max_stops": 1,
  "time_window": {"after": "06:00:00", "before": "12:00:00"},
  "airlines_include": ["KL"],
  "airlines_exclude": ["FR"],
  "sort_by": "price"
}
```

## Response (JSON)

```json
{
  "results": [
    {
      "total_price": "199.99",
      "currency": "EUR",
      "outbound": {
        "dep_time": "2026-06-01T08:00:00",
        "arr_time": "2026-06-01T14:30:00",
        "duration_mins": 390,
        "stops_count": 0,
        "carriers": ["KL"]
      },
      "inbound": null,
      "agents": [],
      "deeplink": null,
      "raw_itinerary_id": "1"
    }
  ],
  "request_id": "..."
}
```

## Notes
- Amadeus requires OAuth2; the client automatically fetches and caches tokens.
- Carrier include/exclude is applied locally (filtering after results).

## Tests

```bash
pytest
```
