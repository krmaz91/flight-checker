from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import List, Optional

from pydantic import BaseModel, Field


class LegView(BaseModel):
    dep_time: datetime
    arr_time: datetime
    duration_mins: int
    stops_count: int
    carriers: List[str] = Field(default_factory=list)
    stops: List[str] = Field(default_factory=list)


class ItineraryView(BaseModel):
    total_price: Decimal | None
    currency: str | None
    outbound: LegView
    inbound: Optional[LegView] = None
    agents: List[str] = Field(default_factory=list)
    deeplink: Optional[str] = None
    raw_itinerary_id: str
