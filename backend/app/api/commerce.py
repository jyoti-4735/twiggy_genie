from typing import Annotated

from fastapi import APIRouter, Query

from app import schemas
from app.api.deps import DB, CurrentUser
from app.services import cart, catalog, orders

router = APIRouter(prefix="/api", tags=["commerce"])


@router.get("/restaurants", response_model=list[schemas.RestaurantOut])
def search(db: DB, user: CurrentUser, filters: Annotated[schemas.SearchFilters, Query()]):
    return catalog.search(db, user, filters)


@router.get("/restaurants/{restaurant_id}/menu", response_model=schemas.RestaurantOut)
def menu(restaurant_id: str, db: DB, user: CurrentUser):
    return catalog.menu(db, user, restaurant_id)


@router.get("/cart", response_model=schemas.CartOut)
def view_cart(db: DB, user: CurrentUser):
    return cart.view(db, user)


@router.post("/cart/items", response_model=schemas.CartOut)
def add_to_cart(body: schemas.AddToCart, db: DB, user: CurrentUser):
    return cart.add(db, user, body)


@router.delete("/cart", status_code=204)
def clear_cart(db: DB, user: CurrentUser):
    cart.clear(db, user)


@router.post("/orders/preview", response_model=schemas.PreviewOut)
def preview(body: schemas.PreviewRequest, db: DB, user: CurrentUser):
    return orders.preview(db, user, body.max_total)


@router.post("/orders", response_model=schemas.OrderOut, status_code=201)
def place(body: schemas.PlaceOrder, db: DB, user: CurrentUser):
    return orders.place(db, user, body)


@router.get("/orders", response_model=list[schemas.OrderOut])
def history(db: DB, user: CurrentUser):
    return orders.history(db, user)


@router.get("/orders/{order_id}", response_model=schemas.OrderOut)
def track(order_id: str, db: DB, user: CurrentUser):
    return orders.track(db, user, order_id)


@router.post("/orders/{order_id}/cancel", response_model=schemas.OrderOut)
def cancel(order_id: str, db: DB, user: CurrentUser):
    return orders.cancel(db, user, order_id)
