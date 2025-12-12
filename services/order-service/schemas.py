from pydantic import BaseModel
from models import OrderStatus


class LocationCoords(BaseModel):
    address: str
    latitude: float
    longitude: float


class OrderCreate(BaseModel):
    client_id: int
    start_location: LocationCoords
    end_location: LocationCoords


class OrderResponse(BaseModel):
    id: int
    client_id: int
    status: OrderStatus
    start_location: str
    end_location: str
    
    class Config:
        from_attributes = True
