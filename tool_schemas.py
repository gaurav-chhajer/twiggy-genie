"""MCP response schemas preserve the commerce service's structured JSON contract."""
from typing import Literal
from typing_extensions import TypedDict

class Dish(TypedDict):
    id: str
    restaurant_id: str
    restaurant_name: str
    name: str
    veg_type: Literal["veg","egg","nonveg"]
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    price: int
    prep_minutes: int
    rating: float
    eta_minutes: int

class Restaurant(TypedDict):
    id: str
    name: str
    city: str
    cuisine: str
    lat: float
    lng: float
    rating: float
    open_hours: str
    is_open: bool
    price_band: int

class CartItem(Dish):
    quantity: int
    line_total: int

from pydantic import BaseModel, model_serializer

class ToolResult(BaseModel):
    error: str | None = None

    @model_serializer(mode="wrap")
    def omit_missing(self, handler):
        # The SDK dumps output models without exclude_none; preserve the original
        # success/error shape by omitting absent optional fields.
        return {k:v for k,v in handler(self).items() if v is not None}

class SearchResult(ToolResult):
    restaurants: list[Restaurant] | None = None
    dishes: list[Dish] | None = None
    count: int | None = None

class MenuResult(ToolResult):
    restaurant: Restaurant | None = None
    dishes: list[Dish] | None = None

class CartResult(ToolResult):
    items: list[CartItem] | None = None
    total: int | None = None
    eta_minutes: int | None = None
    budget: float | None = None
    version: int | None = None

class PreviewResult(CartResult):
    confirmation_id: str | None = None
    expires_at: float | None = None
    requires_budget_override: bool | None = None
    requires_extra_confirmation: bool | None = None

class OrderResult(CartResult):
    order_id: str | None = None
    status: Literal["PLACED","ACCEPTED","PREPARING","OUT_FOR_DELIVERY","DELIVERED","CANCELLED"] | None = None
    created_at: float | None = None
