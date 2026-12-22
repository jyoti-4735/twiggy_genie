"""Order-status simulator. Status is a function of elapsed time, so it survives restarts
and needs no background worker."""
from datetime import datetime

from app.core.config import settings

STATUSES = ("PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED")
CANCELLABLE = ("PLACED", "ACCEPTED")


def simulated_status(placed_at: datetime, prep_minutes: int, eta_minutes: int,
                     now: datetime) -> str:
    minutes = (now - placed_at).total_seconds() / settings.sim_seconds_per_minute
    starts = (0, 2, 4, 4 + prep_minutes, 4 + eta_minutes)
    return [s for s, at in zip(STATUSES, starts) if minutes >= at][-1]
