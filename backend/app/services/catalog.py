from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app import models, schemas
from app.core.errors import DomainError
from app.domain import eta, safety
from app.domain.availability import is_accepting_orders


def dish_out(dish: models.Dish, restaurant: models.Restaurant, user: models.User,
             allergens: list[str]) -> schemas.DishOut:
    reasons = safety.violations(dish.veg_type, dish.jain_friendly, dish.allergens,
                                user.diet, allergens)
    if not is_accepting_orders(restaurant):
        reasons.append("restaurant is closed")
    if restaurant.city != user.city:
        reasons.append(f"restaurant does not deliver to {user.city}")
    return schemas.DishOut(
        dish_id=dish.id, name=dish.name, price=dish.price, veg_type=dish.veg_type,
        jain_friendly=dish.jain_friendly, spice_level=dish.spice_level,
        allergens=dish.allergens, rating=dish.rating, prep_minutes=dish.prep_minutes,
        eta_minutes=eta.eta_minutes(dish.prep_minutes, restaurant, user),
        orderable=not reasons, blocked_reasons=reasons,
    )


def _restaurant_out(r: models.Restaurant, dishes: list[schemas.DishOut]) -> schemas.RestaurantOut:
    return schemas.RestaurantOut(
        restaurant_id=r.id, name=r.name, cuisine=r.cuisine, rating=r.rating,
        price_band=r.price_band, accepting_orders=is_accepting_orders(r),
        description=safety.sanitize(r.description), dishes=dishes,
    )


def search(db: Session, user: models.User,
           f: schemas.SearchFilters) -> list[schemas.RestaurantOut]:
    """Only returns dishes this user can safely order right now."""
    allergens = safety.normalize_allergens([*user.allergens, *f.exclude_allergens])
    stmt = (select(models.Restaurant).options(selectinload(models.Restaurant.dishes))
            .where(models.Restaurant.city == user.city))
    if f.cuisine:
        stmt = stmt.where(func.lower(models.Restaurant.cuisine) == f.cuisine.strip().lower())
    if f.min_rating:
        stmt = stmt.where(models.Restaurant.rating >= f.min_rating)

    words = (f.query or "").lower().split()
    results = []
    for r in db.scalars(stmt):
        if not is_accepting_orders(r):
            continue
        matches = []
        for dish in r.dishes:
            text = f"{dish.name} {r.name}".lower()
            if words and not all(w in text for w in words):
                continue
            if f.veg_only and dish.veg_type != "veg":
                continue
            if f.max_price and dish.price > f.max_price:
                continue
            if f.min_spice is not None and dish.spice_level < f.min_spice:
                continue
            if f.max_spice is not None and dish.spice_level > f.max_spice:
                continue
            out = dish_out(dish, r, user, allergens)
            if out.orderable and not (f.max_eta_minutes and out.eta_minutes > f.max_eta_minutes):
                matches.append(out)
        if matches:
            matches.sort(key=lambda d: (-d.rating, d.price, d.dish_id))
            results.append(_restaurant_out(r, matches[:5]))
    results.sort(key=lambda r: (-r.rating, r.dishes[0].eta_minutes, r.restaurant_id))
    return results[: f.limit]


def menu(db: Session, user: models.User, restaurant_id: str) -> schemas.RestaurantOut:
    """Full menu, with each dish marked so an agent can explain why something is blocked."""
    r = db.get(models.Restaurant, restaurant_id)
    if not r:
        raise DomainError("RESTAURANT_NOT_FOUND", f"No restaurant {restaurant_id}.", 404)
    return _restaurant_out(r, [dish_out(d, r, user, user.allergens)
                               for d in sorted(r.dishes, key=lambda d: d.id)])
