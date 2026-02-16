from __future__ import annotations

from datetime import date, time
from decimal import Decimal
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field, field_validator


class SortBy(str, Enum):
    price = "price"
    duration = "duration"
    departure = "departure"


class CabinClass(str, Enum):
    economy = "economy"
    premium_economy = "premium_economy"
    business = "business"
    first = "first"


class TimeWindow(BaseModel):
    after: Optional[time] = None
    before: Optional[time] = None


class SearchRequest(BaseModel):
    origin: str = Field(..., description="Origin place/entity code or name")
    destination: str = Field(..., description="Destination place/entity code or name")
    depart_date: date
    return_date: Optional[date] = None
    adults: int = Field(1, ge=1, le=9)
    children_ages: List[int] = Field(default_factory=list)
    cabin_class: Optional[CabinClass] = None
    nearby_airports: bool = False
    include_sustainability_data: bool = True
    market: str = "NL"
    locale: str = "nl-NL"
    currency: str = "EUR"

    max_price: Optional[Decimal] = None
    max_stops: Optional[int] = Field(None, ge=0, le=4)
    time_window: Optional[TimeWindow] = None
    airlines_include: List[str] = Field(default_factory=list)
    airlines_exclude: List[str] = Field(default_factory=list)
    agents_include: List[str] = Field(default_factory=list)
    agents_exclude: List[str] = Field(default_factory=list)

    sort_by: SortBy = SortBy.price

    @field_validator("children_ages")
    @classmethod
    def validate_children(cls, v: List[int]) -> List[int]:
        for age in v:
            if age < 0 or age > 17:
                raise ValueError("children_ages must be 0-17")
        return v


class SearchResponse(BaseModel):
    results: List["ItineraryView"]
    request_id: str


class TuesdayResult(BaseModel):
    date: date
    min_price: Decimal | None
    currency: str
    offers_count: int


class TuesdayRequest(BaseModel):
    origin: str
    destination: str
    year: int
    return_days: int = Field(7, ge=0, le=60)
    adults: int = Field(1, ge=1, le=9)
    cabin_class: Optional[CabinClass] = None
    currency: str = "EUR"
    max_stops: Optional[int] = Field(None, ge=0, le=4)
    time_window: Optional[TimeWindow] = None
    airlines_include: List[str] = Field(default_factory=list)
    airlines_exclude: List[str] = Field(default_factory=list)
    limit: Optional[int] = Field(None, ge=1, le=60)
    start_from_today: bool = True


class TuesdayResponse(BaseModel):
    results: List[TuesdayResult]
    request_id: str


from .view import ItineraryView  # noqa: E402
