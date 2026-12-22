"""preview_order -> place_order. The confirmation id is server state bound to one user and
one exact cart, so no prompt (or injected text) can talk its way past it."""
import hashlib
import json
import secrets
from datetime import timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app import models, schemas
from app.core.clock import utcnow
from app.core.config import settings
from app.core.errors import DomainError
from app.domain import lifecycle
from app.services import cart as cart_service


def _checked_cart(db: Session, user: models.User) -> schemas.CartOut:
    """Re-validate at the last moment: profile or restaurant may have changed."""
    rows = cart_service.items(db, user)
    if not rows:
        raise DomainError("EMPTY_CART", "The cart is empty.", 409)
    for row in rows:
        cart_service.assert_orderable(row.dish, user)
    return cart_service.view(db, user)


def _fingerprint(cart: schemas.CartOut, user: models.User) -> str:
    payload = [[(i.dish_id, i.quantity, i.price) for i in cart.items],
               user.address, user.lat, user.lng]
    return hashlib.sha256(json.dumps(payload).encode()).hexdigest()


def preview(db: Session, user: models.User, max_total: int | None = None) -> schemas.PreviewOut:
    cart = _checked_cart(db, user)
    if max_total and cart.total > max_total:
        raise DomainError("OVER_LIMIT", f"Total ₹{cart.total} exceeds your limit of "
                          f"₹{max_total}.", 409, total=cart.total)
    confirmation = models.Confirmation(
        id="cnf_" + secrets.token_urlsafe(18), user_id=user.id,
        cart_hash=_fingerprint(cart, user), total=cart.total,
        expires_at=utcnow() + timedelta(seconds=settings.confirmation_ttl_seconds))
    db.add(confirmation)
    db.commit()
    high = cart.total > settings.high_value_threshold
    warnings = []
    if cart.over_budget:
        warnings.append(f"Total ₹{cart.total} is above your usual budget of ₹{user.budget}.")
    if high:
        warnings.append(f"Total is above ₹{settings.high_value_threshold}: ask the user again.")
    return schemas.PreviewOut(
        **cart.model_dump(), confirmation_id=confirmation.id,
        expires_in_seconds=settings.confirmation_ttl_seconds,
        delivery_address=user.address, needs_high_value_confirmation=high, warnings=warnings)


def place(db: Session, user: models.User, req: schemas.PlaceOrder) -> schemas.OrderOut:
    conf = db.get(models.Confirmation, req.confirmation_id)
    if not conf or conf.user_id != user.id:
        raise DomainError("INVALID_CONFIRMATION", "Unknown confirmation id. "
                          "Call preview_order first.", 409)
    if conf.used_at:
        raise DomainError("CONFIRMATION_USED", "This confirmation was already used.", 409)
    if conf.expires_at < utcnow():
        raise DomainError("CONFIRMATION_EXPIRED", "Confirmation expired. Preview again.", 409)
    cart = _checked_cart(db, user)
    if _fingerprint(cart, user) != conf.cart_hash:
        raise DomainError("CART_CHANGED", "The cart, a price or the address changed. "
                          "Preview again.", 409)
    if cart.total > settings.high_value_threshold and not req.confirm_high_value:
        raise DomainError("HIGH_VALUE_CONFIRMATION_REQUIRED",
                          f"Total ₹{cart.total} is above ₹{settings.high_value_threshold}. "
                          "Ask the user again, then set confirm_high_value=true.", 409)

    # Atomic claim: of two concurrent calls only one can flip used_at.
    claimed = db.execute(update(models.Confirmation)
                         .where(models.Confirmation.id == conf.id,
                                models.Confirmation.used_at.is_(None))
                         .values(used_at=utcnow()))
    if claimed.rowcount != 1:
        db.rollback()
        raise DomainError("CONFIRMATION_USED", "This confirmation was already used.", 409)

    order = models.Order(
        id="ORD-" + secrets.token_hex(6).upper(), user_id=user.id,
        restaurant_id=cart.restaurant_id, total=cart.total, address=user.address,
        prep_minutes=max(i.dish.prep_minutes for i in cart_service.items(db, user)),
        eta_minutes=cart.eta_minutes,
        items=[models.OrderItem(dish_id=i.dish_id, name=i.name, price=i.price,
                                quantity=i.quantity) for i in cart.items])
    db.add(order)
    cart_service.clear(db, user, commit=False)
    db.commit()
    return _out(db, order)


def _sync_status(db: Session, order: models.Order) -> None:
    if order.status in ("CANCELLED", "DELIVERED"):
        return
    status = lifecycle.simulated_status(order.placed_at, order.prep_minutes,
                                        order.eta_minutes, utcnow())
    if status != order.status:
        order.status = status
        db.commit()


def _out(db: Session, order: models.Order) -> schemas.OrderOut:
    _sync_status(db, order)
    return schemas.OrderOut(
        order_id=order.id, status=order.status,
        restaurant_name=db.get(models.Restaurant, order.restaurant_id).name,
        items=[schemas.CartLine(dish_id=i.dish_id, name=i.name, price=i.price,
                                quantity=i.quantity, line_total=i.price * i.quantity)
               for i in order.items],
        total=order.total, eta_minutes=order.eta_minutes, delivery_address=order.address,
        placed_at=order.placed_at.isoformat() + "Z",
        can_cancel=order.status in lifecycle.CANCELLABLE)


def _owned(db: Session, user: models.User, order_id: str) -> models.Order:
    order = db.get(models.Order, order_id)
    if not order or order.user_id != user.id:  # same answer: do not reveal others' orders
        raise DomainError("ORDER_NOT_FOUND", f"No order {order_id}.", 404)
    return order


def track(db: Session, user: models.User, order_id: str) -> schemas.OrderOut:
    return _out(db, _owned(db, user, order_id))


def history(db: Session, user: models.User) -> list[schemas.OrderOut]:
    rows = db.scalars(select(models.Order).where(models.Order.user_id == user.id)
                      .order_by(models.Order.placed_at.desc()).limit(20))
    return [_out(db, o) for o in rows]


def cancel(db: Session, user: models.User, order_id: str) -> schemas.OrderOut:
    order = _owned(db, user, order_id)
    _sync_status(db, order)
    if order.status not in lifecycle.CANCELLABLE:
        raise DomainError("CANNOT_CANCEL", f"Order is {order.status}; it can only be cancelled "
                          "before preparation starts.", 409)
    order.status = "CANCELLED"
    db.commit()
    return _out(db, order)
