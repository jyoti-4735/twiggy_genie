"""Typed inputs and outputs, shared by the REST API now and the MCP tools next."""
from typing import Literal

from pydantic import BaseModel, EmailStr, Field

Diet = Literal["veg", "jain", "eggetarian", "nonveg"]


class Profile(BaseModel):
    diet: Diet = "nonveg"
    allergens: list[str] = Field(default_factory=list)
    city: str
    budget: int | None = Field(None, gt=0)
    name: str = ""
    address: str = ""
    lat: float | None = Field(None, ge=-90, le=90)
    lng: float | None = Field(None, ge=-180, le=180)


class SignUp(Profile):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class Login(BaseModel):
    email: EmailStr
    password: str


class ProfileUpdate(BaseModel):
    diet: Diet | None = None
    allergens: list[str] | None = None
    city: str | None = None
    budget: int | None = Field(None, gt=0)
    name: str | None = None
    address: str | None = None
    lat: float | None = Field(None, ge=-90, le=90)
    lng: float | None = Field(None, ge=-180, le=180)


class ProfileOut(BaseModel):
    email: str
    name: str
    address: str
    city: str
    diet: Diet
    allergens: list[str]
    budget: int


class TokenOut(BaseModel):
    token: str


class SearchFilters(BaseModel):
    query: str | None = Field(None, description="Text in a dish or restaurant name")
    cuisine: str | None = None
    veg_only: bool = False
    max_price: int | None = Field(None, gt=0, description="Maximum price per dish, rupees")
    min_rating: float | None = Field(None, ge=0, le=5)
    max_eta_minutes: int | None = Field(None, gt=0)
    min_spice: int | None = Field(None, ge=0, le=5)
    max_spice: int | None = Field(None, ge=0, le=5)
    exclude_allergens: list[str] = Field(default_factory=list,
                                         description="Added to the profile's allergens")
    limit: int = Field(10, ge=1, le=30)


class DishOut(BaseModel):
    dish_id: str
    name: str
    price: int
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    rating: float
    prep_minutes: int
    eta_minutes: int
    orderable: bool
    blocked_reasons: list[str]


class RestaurantOut(BaseModel):
    restaurant_id: str
    name: str
    cuisine: str
    rating: float
    price_band: int
    accepting_orders: bool
    description: str
    dishes: list[DishOut]


class CartLine(BaseModel):
    dish_id: str
    name: str
    price: int
    quantity: int
    line_total: int


class CartOut(BaseModel):
    restaurant_id: str | None
    restaurant_name: str | None
    items: list[CartLine]
    total: int
    eta_minutes: int | None
    budget: int
    over_budget: bool


class AddToCart(BaseModel):
    dish_id: str
    quantity: int = Field(1, ge=0, le=100)
    mode: Literal["add", "set"] = Field("add", description="set with quantity 0 removes the dish")
    replace_cart: bool = Field(False, description="Empty a cart from another restaurant first")


class PreviewRequest(BaseModel):
    max_total: int | None = Field(None, gt=0, description="The limit the user stated, if any")


class PreviewOut(CartOut):
    confirmation_id: str
    expires_in_seconds: int
    delivery_address: str
    needs_high_value_confirmation: bool
    warnings: list[str]


class PlaceOrder(BaseModel):
    confirmation_id: str
    confirm_high_value: bool = Field(
        False, description="Set only after the user separately approves a total above ₹2,000")


class OrderOut(BaseModel):
    order_id: str
    status: str
    restaurant_name: str
    items: list[CartLine]
    total: int
    eta_minutes: int
    delivery_address: str
    placed_at: str
    can_cancel: bool


class SearchResult(BaseModel):
    restaurants: list[RestaurantOut]
    note: str
