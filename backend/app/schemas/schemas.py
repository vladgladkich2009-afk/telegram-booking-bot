from datetime import datetime
from pydantic import BaseModel, Field
from typing import Optional, List
from uuid import UUID

# --- Схемы для Услуг ---
class ServiceBase(BaseModel):
    name: str
    duration_minutes: int
    price: int
    description: Optional[str] = None

class ServiceCreate(ServiceBase):
    pass

class ServiceResponse(ServiceBase):
    id: UUID
    class Config:
        from_attributes = True

# --- Схемы для Сотрудников ---
class EmployeeBase(BaseModel):
    name: str
    telegram_id: Optional[int] = None
    working_hours: Optional[dict] = None # JSON формат

class EmployeeResponse(EmployeeBase):
    id: UUID
    is_active: bool
    class Config:
        from_attributes = True

# --- Схемы для Записей (Booking) ---
class BookingCreate(BaseModel):
    client_telegram_id: int
    employee_id: UUID
    service_id: UUID
    start_time: datetime

class BookingResponse(BaseModel):
    id: UUID
    client_id: UUID
    employee_id: UUID
    service_id: UUID
    start_time: datetime
    end_time: datetime
    status: str
    class Config:
        from_attributes = True

# --- Схемы для Свободных слотов (Самое важное!) ---
class AvailableSlot(BaseModel):
    time: datetime
    is_available: bool