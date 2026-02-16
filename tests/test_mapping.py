from __future__ import annotations

from flight_scanner.models.amadeus import map_offers, parse_offers_response


def test_map_offers_basic():
    response = {
        "dictionaries": {"carriers": {"KL": "KLM Royal Dutch Airlines"}},
        "data": [
            {
                "id": "1",
                "price": {"total": "199.99", "currency": "EUR"},
                "itineraries": [
                    {
                        "duration": "PT6H30M",
                        "segments": [
                            {
                                "carrierCode": "KL",
                                "departure": {"at": "2026-06-01T08:00:00"},
                                "arrival": {"at": "2026-06-01T10:30:00", "iataCode": "FRA"},
                            },
                            {
                                "carrierCode": "KL",
                                "departure": {"at": "2026-06-01T11:30:00"},
                                "arrival": {"at": "2026-06-01T14:30:00"},
                            }
                        ],
                    }
                ],
            }
        ]
    }

    parsed = parse_offers_response(response)
    itineraries = map_offers(parsed)
    assert len(itineraries) == 1
    itin = itineraries[0]
    assert str(itin.total_price) == "199.99"
    assert itin.currency == "EUR"
    assert itin.outbound.carriers == ["KLM Royal Dutch Airlines"]
    assert itin.outbound.duration_mins == 390
    assert itin.outbound.stops == ["FRA"]
