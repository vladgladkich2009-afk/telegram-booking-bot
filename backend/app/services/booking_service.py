from datetime import datetime, timedelta, time
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List

from app.models.models import Employee, Service, Booking, BookingStatus

# Вспомогательная функция для парсинга времени из JSON
def parse_time(time_str: str) -> time:
    return datetime.strptime(time_str, "%H:%M").time()

async def get_available_slots(
    db: AsyncSession, 
    employee_id: str, 
    service_id: str, 
    target_date: datetime
) -> List[datetime]:
    """
    Рассчитывает свободные слоты для сотрудника на конкретную дату.
    """
    # 1. Получаем сотрудника и услугу
    employee = await db.get(Employee, employee_id)
    service = await db.get(Service, service_id)
    
    if not employee or not service:
        return []

    # 2. Определяем день недели (0=Monday, 6=Sunday)
    day_of_week = target_date.weekday()
    days_map = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
    current_day_str = days_map[day_of_week]

    # 3. Проверяем рабочий график
    working_hours = employee.working_hours or {}
    day_schedule = working_hours.get(current_day_str)
    
    if not day_schedule or not day_schedule.get("start"):
        return [] # Выходной

    work_start = parse_time(day_schedule["start"])
    work_end = parse_time(day_schedule["end"])
    
    # Переводим в datetime для сравнения
    day_start_dt = datetime.combine(target_date.date(), work_start)
    day_end_dt = datetime.combine(target_date.date(), work_end)

    # 4. Получаем все занятые слоты сотрудника на этот день
    stmt = select(Booking).where(
        Booking.employee_id == employee_id,
        Booking.start_time >= day_start_dt,
        Booking.start_time < day_end_dt,
        Booking.status != BookingStatus.CANCELLED
    )
    result = await db.execute(stmt)
    existing_bookings = result.scalars().all()

    # 5. Генерируем возможные слоты (шаг 30 минут)
    step = timedelta(minutes=30)
    duration = timedelta(minutes=service.duration_minutes)
    available_slots = []

    current_time = day_start_dt
    while current_time + duration <= day_end_dt:
        slot_end_time = current_time + duration
        
        # Проверяем пересечения с существующими записями
        is_busy = False
        for booking in existing_bookings:
            # Условие пересечения интервалов
            if current_time < booking.end_time and slot_end_time > booking.start_time:
                is_busy = True
                break
        
        if not is_busy:
            available_slots.append(current_time)
            
        current_time += step

    return available_slots