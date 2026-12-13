from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List
from datetime import datetime

from app.core.database import get_session
from app.models.models import Service, Employee, Booking, Client, BookingStatus
from app.schemas.schemas import ServiceResponse, EmployeeResponse, BookingCreate, BookingResponse
from app.services.booking_service import get_available_slots

router = APIRouter()

# --- Услуги ---
@router.get("/services", response_model=List[ServiceResponse])
async def get_services(db: AsyncSession = Depends(get_session)):
    result = await db.execute(select(Service).where(Service.id.isnot(None))) # Просто получаем все
    # (В реальном проекте лучше использовать .scalars().all() и proper query)
    from sqlalchemy import select
    result = await db.execute(select(Service))
    return result.scalars().all()

# --- Сотрудники ---
@router.get("/employees", response_model=List[EmployeeResponse])
async def get_employees(db: AsyncSession = Depends(get_session)):
    from sqlalchemy import select
    result = await db.execute(select(Employee).where(Employee.is_active == True))
    return result.scalars().all()

# --- Расчет слотов (Главная фишка) ---
@router.get("/slots/{employee_id}/{service_id}")
async def get_slots(employee_id: str, service_id: str, date: str, db: AsyncSession = Depends(get_session)):
    try:
        target_date = datetime.fromisoformat(date)
    except ValueError:
        raise HTTPException(status_code=400, detail="Неверный формат даты. Используйте ISO формат (YYYY-MM-DD)")
    
    slots = await get_available_slots(db, employee_id, service_id, target_date)
    return {"slots": [slot.isoformat() for slot in slots]}

# --- Создание записи ---
@router.post("/bookings", response_model=BookingResponse)
async def create_booking(booking_data: BookingCreate, db: AsyncSession = Depends(get_session)):
    # 1. Находим или создаем клиента
    from sqlalchemy import select
    client_result = await db.execute(select(Client).where(Client.telegram_user_id == booking_data.client_telegram_id))
    client = client_result.scalars().first()
    
    if not client:
        client = Client(telegram_user_id=booking_data.client_telegram_id)
        db.add(client)
        await db.flush() # Получаем ID клиента, не коммитя транзакцию

    # 2. Получаем длительность услуги для расчета end_time
    service = await db.get(Service, booking_data.service_id)
    if not service:
        raise HTTPException(status_code=404, detail="Услуга не найдена")
    
    from datetime import timedelta
    end_time = booking_data.start_time + timedelta(minutes=service.duration_minutes)

    # 3. Создаем запись
    new_booking = Booking(
        client_id=client.id,
        employee_id=booking_data.employee_id,
        service_id=booking_data.service_id,
        start_time=booking_data.start_time,
        end_time=end_time,
        status=BookingStatus.CONFIRMED
    )
    db.add(new_booking)
    await db.commit()
    await db.refresh(new_booking)
    
    return new_booking