from pydantic import BaseModel
from models import OrderStatus


class LocationCoords(BaseModel):
    address: str
    latitude: float
    longitude: float


class OrderCreate(BaseModel):
    client_id: int
    start_location: LocationCoords
    end_location: LocationCoords | None = None


class OrderResponse(BaseModel):
    id: int
    client_id: int
    status: OrderStatus
    start_location: str
    end_location: str | None = None
    price: float | None = None

    class Config:
        from_attributes = True
