from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app import models, schemas
from app.core.config import settings
from app.core.errors import DomainError
from app.domain import eta
from app.services.catalog import dish_out


def items(db: Session, user: models.User) -> list[models.CartItem]:
    return list(db.scalars(select(models.CartItem)
                           .where(models.CartItem.user_id == user.id)
                           .order_by(models.CartItem.dish_id)))


def assert_orderable(dish: models.Dish, user: models.User) -> None:
    reasons = dish_out(dish, dish.restaurant, user, user.allergens).blocked_reasons
    if reasons:
        raise DomainError("DISH_NOT_ALLOWED", f"{dish.name}: {'; '.join(reasons)}.", 409,
                          dish_id=dish.id, reasons=reasons)


def view(db: Session, user: models.User) -> schemas.CartOut:
    rows = items(db, user)
    lines = [schemas.CartLine(dish_id=i.dish_id, name=i.dish.name, price=i.dish.price,
                              quantity=i.quantity, line_total=i.dish.price * i.quantity)
             for i in rows]
    total = sum(line.line_total for line in lines)
    restaurant = rows[0].dish.restaurant if rows else None
    return schemas.CartOut(
        restaurant_id=restaurant.id if restaurant else None,
        restaurant_name=restaurant.name if restaurant else None,
        items=lines, total=total,
        eta_minutes=eta.eta_minutes(max(i.dish.prep_minutes for i in rows), restaurant, user)
        if rows else None,
        budget=user.budget, over_budget=total > user.budget,
    )


def add(db: Session, user: models.User, req: schemas.AddToCart) -> schemas.CartOut:
    dish = db.get(models.Dish, req.dish_id)
    if not dish:
        raise DomainError("DISH_NOT_FOUND", f"No dish {req.dish_id}.", 404)
    current = db.get(models.CartItem, (user.id, dish.id))
    quantity = req.quantity + (current.quantity if current and req.mode == "add" else 0)

    if quantity == 0:  # removing is always allowed
        if current:
            db.delete(current)
            db.commit()
        return view(db, user)

    assert_orderable(dish, user)
    if quantity > settings.max_quantity_per_dish:
        raise DomainError("QUANTITY_LIMIT",
                          f"At most {settings.max_quantity_per_dish} of one dish.", 409)
    others = [i for i in items(db, user) if i.dish.restaurant_id != dish.restaurant_id]
    if others:
        if not req.replace_cart:
            raise DomainError(
                "DIFFERENT_RESTAURANT",
                f"Your cart has items from {others[0].dish.restaurant.name}. "
                "Ask the user, then retry with replace_cart=true.", 409)
        clear(db, user, commit=False)
    if current:
        current.quantity = quantity
    else:
        db.add(models.CartItem(user_id=user.id, dish_id=dish.id, quantity=quantity))
    db.commit()
    return view(db, user)


def clear(db: Session, user: models.User, commit: bool = True) -> None:
    db.execute(delete(models.CartItem).where(models.CartItem.user_id == user.id))
    if commit:
        db.commit()
