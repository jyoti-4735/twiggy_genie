from math import asin, ceil, cos, radians, sin, sqrt

from app.core.config import settings


def distance_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    dlat, dlng = radians(lat2 - lat1), radians(lng2 - lng1)
    h = sin(dlat / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlng / 2) ** 2
    return 2 * 6371 * asin(sqrt(h))


def travel_minutes(km: float) -> int:
    return ceil(km / settings.delivery_speed_kmph * 60)


def eta_minutes(prep_minutes: int, restaurant, user) -> int:
    km = distance_km(restaurant.lat, restaurant.lng, user.lat, user.lng)
    return prep_minutes + travel_minutes(km)
