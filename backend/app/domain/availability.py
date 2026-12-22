from datetime import datetime, time

from app.core.clock import now_ist
from app.core.config import settings


def within_hours(open_hours: str, at: datetime) -> bool:
    start, end = (time.fromisoformat(p) for p in open_hours.split("-"))
    now = at.time()
    if start <= end:
        return start <= now < end
    return now >= start or now < end  # crosses midnight, e.g. 18:00-02:00


def is_accepting_orders(restaurant, at: datetime | None = None) -> bool:
    if not restaurant.is_open:
        return False
    return not settings.enforce_open_hours or within_hours(restaurant.open_hours, at or now_ist())
