import uuid
import logging
from datetime import datetime, timedelta, time
from typing import List

from aiogram import Router, F, Bot
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session
from app.models.models import (
    Service, Employee, Booking, Client, BookingStatus
)
from app.states import BookingStates
from app.keyboards.inline import (
    get_start_keyboard, get_services_keyboard, get_employees_keyboard, 
    get_dates_keyboard, get_times_keyboard, get_cancel_keyboard
)
from app.services.notify_service import notify_employee_about_new_booking

logger = logging.getLogger(__name__)
router = Router()

# --- Вспомогательные функции ---

async def get_db() -> AsyncSession:
    async for session in get_session():
        return session

def get_day_of_week_str(date_obj: datetime.date) -> str:
    days = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
    return days[date_obj.weekday()]

async def calculate_free_slots(
    db: AsyncSession, 
    employee_id: str, 
    service_duration: int, 
    target_date: datetime.date
) -> List[datetime]:
    """Рассчитывает свободные слоты на основе графика мастера и занятых слотов."""
    # 1. Получаем мастера
    emp = await db.get(Employee, employee_id)
    if not emp or not emp.working_hours:
        return []

    day_str = get_day_of_week_str(target_date)
    schedule = emp.working_hours.get(day_str)
    
    if not schedule or not schedule.get("start"):
        return [] # Выходной

    work_start = datetime.strptime(schedule["start"], "%H:%M").time()
    work_end = datetime.strptime(schedule["end"], "%H:%M").time()
    
    day_start_dt = datetime.combine(target_date, work_start)
    day_end_dt = datetime.combine(target_date, work_end)

    # 2. Получаем занятые слоты
    stmt = select(Booking).where(
        Booking.employee_id == employee_id,
        Booking.start_time >= day_start_dt,
        Booking.end_time <= day_end_dt,
        Booking.status.in_([BookingStatus.CONFIRMED, BookingStatus.PENDING])
    )
    result = await db.execute(stmt)
    busy_bookings = result.scalars().all()

    # 3. Генерируем слоты (шаг 30 минут)
    step = timedelta(minutes=30)
    duration_td = timedelta(minutes=service_duration)
    free_slots = []

    current_time = day_start_dt
    while current_time + duration_td <= day_end_dt:
        slot_end = current_time + duration_td
        is_busy = False
        
        for b in busy_bookings:
            # Проверка пересечения интервалов
            if current_time < b.end_time and slot_end > b.start_time:
                is_busy = True
                break
        
        if not is_busy:
            free_slots.append(current_time)
            
        current_time += step

    return free_slots

# --- Основные команды ---

@router.message(F.text == "/start")
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        f"👋 <b>Здравствуйте, {message.from_user.full_name}!</b>\n\n"
        "Я бот для онлайн-записи. Чем могу помочь?",
        reply_markup=get_start_keyboard(),
        parse_mode="HTML"
    )

@router.message(F.text == "/help")
async def cmd_help(message: Message):
    text = (
        "ℹ️ <b>Помощь</b>\n\n"
        "📝 <b>/book</b> — Записаться на услугу\n"
        "📋 <b>/mybookings</b> — Мои активные записи\n"
        "🕰 <b>/history</b> — История посещений\n"
        "❓ <b>/help</b> — Эта справка\n\n"
        "Если у вас остались вопросы, напишите администратору."
    )
    await message.answer(text, parse_mode="HTML")

# --- Пошаговая запись (FSM) ---

@router.callback_query(F.data == "book")
@router.message(F.text == "/book")
async def start_booking(event: Message | CallbackQuery, state: FSMContext):
    await state.clear()
    db = await get_db()
    
    # Получаем активные услуги
    result = await db.execute(select(Service))
    services = result.scalars().all()
    
    if not services:
        msg = "К сожалению, сейчас нет доступных услуг. Попробуйте позже."
        if isinstance(event, CallbackQuery):
            await event.message.answer(msg)
            await event.answer()
        else:
            await event.answer(msg)
        return

    # Сохраняем услуги в состояние для быстрого доступа
    services_dict = {str(s.id): {"name": s.name, "price": s.price, "duration": s.duration_minutes} for s in services}
    await state.update_data(services=services_dict)
    await state.set_state(BookingStates.waiting_for_service)
    
    msg_text = "🛎 <b>Шаг 1/4:</b> Выберите услугу:"
    if isinstance(event, CallbackQuery):
        await event.message.answer(msg_text, reply_markup=get_services_keyboard(services), parse_mode="HTML")
        await event.answer()
    else:
        await event.answer(msg_text, reply_markup=get_services_keyboard(services), parse_mode="HTML")

@router.callback_query(BookingStates.waiting_for_service)
async def process_service(callback: CallbackQuery, state: FSMContext):
    # Извлекаем ID из callback_data (предполагается формат "service:{id}")
    # В вашем keyboards/inline.py используется ServiceCallback, здесь упростим парсинг
    service_id = callback.data.split(":")[1] if ":" in callback.data else callback.data
    
    data = await state.get_data()
    service_info = data['services'].get(service_id)
    
    if not service_info:
        await callback.answer("Ошибка: услуга не найдена", show_alert=True)
        return

    await state.update_data(service_id=service_id, service_info=service_info)
    await state.set_state(BookingStates.waiting_for_employee)
    
    db = await get_db()
    result = await db.execute(select(Employee).where(Employee.is_active == True))
    employees = result.scalars().all()
    
    if not employees:
        await callback.message.answer("Нет свободных мастеров.")
        await callback.answer()
        return

    await callback.message.edit_text(
        "👨‍🔧 <b>Шаг 2/4:</b> Выберите мастера:",
        reply_markup=get_employees_keyboard(employees),
        parse_mode="HTML"
    )
    await callback.answer()

@router.callback_query(BookingStates.waiting_for_employee)
async def process_employee(callback: CallbackQuery, state: FSMContext):
    employee_id = callback.data.split(":")[1] if ":" in callback.data else callback.data
    await state.update_data(employee_id=employee_id)
    await state.set_state(BookingStates.waiting_for_date)
    
    # Генерируем даты на 7 дней вперед
    dates = [datetime.now().date() + timedelta(days=i) for i in range(7)]
    
    await callback.message.edit_text(
        "📅 <b>Шаг 3/4:</b> Выберите дату:",
        reply_markup=get_dates_keyboard(dates),
        parse_mode="HTML"
    )
    await callback.answer()

@router.callback_query(BookingStates.waiting_for_date)
async def process_date(callback: CallbackQuery, state: FSMContext):
    # Парсим дату из callback (формат зависит от вашей клавиатуры, предполагаем YYYY-MM-DD)
    date_str = callback.data.split(":")[1] if ":" in callback.data else callback.data
    try:
        target_date = datetime.strptime(date_str, "%Y-%m-%d").date()
    except ValueError:
        await callback.answer("Неверный формат даты", show_alert=True)
        return

    await state.update_data(date=target_date)
    
    # Рассчитываем слоты
    data = await state.get_data()
    db = await get_db()
    service_duration = data['service_info']['duration']
    
    free_slots = await calculate_free_slots(db, data['employee_id'], service_duration, target_date)
    
    if not free_slots:
        await callback.message.edit_text("😔 К сожалению, на эту дату нет свободных окон. Выберите другую дату:", reply_markup=get_dates_keyboard([datetime.now().date() + timedelta(days=i) for i in range(7)]))
        await callback.answer()
        return

    await state.set_state(BookingStates.waiting_for_time)
    await callback.message.edit_text(
        "⏰ <b>Шаг 4/4:</b> Выберите удобное время:",
        reply_markup=get_times_keyboard(free_slots),
        parse_mode="HTML"
    )
    await callback.answer()

@router.callback_query(BookingStates.waiting_for_time)
async def process_time(callback: CallbackQuery, state: FSMContext):
    time_str = callback.data.split(":")[1] if ":" in callback.data else callback.data
    try:
        selected_time = datetime.fromisoformat(time_str)
    except ValueError:
        # Если передано просто время HH:MM
        date_obj = (await state.get_data())['date']
        selected_time = datetime.combine(date_obj, datetime.strptime(time_str, "%H:%M").time())

    await state.update_data(time=selected_time)
    await state.set_state(BookingStates.confirmation)
    
    data = await state.get_data()
    service = data['service_info']
    
    text = (
        f"✅ <b>Проверьте данные записи:</b>\n\n"
        f"🛎 Услуга: {service['name']}\n"
        f"💰 Цена: {service['price']}₽\n"
        f"📅 Дата: {selected_time.strftime('%d.%m.%Y')}\n"
        f"⏰ Время: {selected_time.strftime('%H:%M')}\n\n"
        f"Всё верно?"
    )
    
    await callback.message.edit_text(text, reply_markup=get_cancel_keyboard(), parse_mode="HTML")
    await callback.answer()

@router.callback_query(F.data == "confirm_yes", BookingStates.confirmation)
async def confirm_booking(callback: CallbackQuery, state: FSMContext, bot: Bot):
    data = await state.get_data()
    db = await get_db()
    
    # 1. Находим или создаем клиента
    result = await db.execute(select(Client).where(Client.telegram_user_id == callback.from_user.id))
    client = result.scalars().first()
    if not client:
        client = Client(
            telegram_user_id=callback.from_user.id, 
            name=callback.from_user.full_name,
            is_blacklisted=False
        )
        db.add(client)
        await db.flush()
        
    if client.is_blacklisted:
        await callback.message.edit_text("⛔️ Вам отказано в записи.")
        await state.clear()
        await callback.answer()
        return

    # 2. Создаем запись
    start_time = data['time']
    service_duration = data['service_info']['duration']
    end_time = start_time + timedelta(minutes=service_duration)
    
    new_booking = Booking(
        id=uuid.uuid4(),
        client_id=client.id,
        employee_id=data['employee_id'],
        service_id=data['service_id'],
        start_time=start_time,
        end_time=end_time,
        status=BookingStatus.CONFIRMED,
        created_at=datetime.now()
    )
    db.add(new_booking)
    await db.commit()
    
    # 3. Уведомляем мастера (асинхронно, не блокируя ответ клиенту)
    try:
        await notify_employee_about_new_booking(bot, new_booking)
    except Exception as e:
        logger.error(f"Ошибка отправки уведомления мастеру: {e}")

    await state.clear()
    await callback.message.edit_text(
        "🎉 <b>Вы успешно записаны!</b>\n\n"
        "Мы пришлем вам напоминание за день и за час до визита.\n"
        "Если планы изменятся, вы можете отменить запись через /mybookings",
        parse_mode="HTML"
    )
    await callback.answer()

@router.callback_query(F.data == "cancel_booking", BookingStates.confirmation)
async def cancel_booking_flow(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text("Запись отменена. Главное меню:", reply_markup=get_start_keyboard())
    await callback.answer()

# --- Мои записи и История ---

@router.message(F.text == "/mybookings")
@router.callback_query(F.data == "my_bookings")
async def show_my_bookings(event: Message | CallbackQuery, state: FSMContext):
    await state.clear()
    db = await get_db()
    
    # Находим клиента
    result = await db.execute(select(Client).where(Client.telegram_user_id == event.from_user.id))
    client = result.scalars().first()
    
    if not client:
        text = "У вас пока нет записей."
    else:
        # Ищем активные записи
        bookings_result = await db.execute(
            select(Booking).where(
                Booking.client_id == client.id,
                Booking.status.in_([BookingStatus.CONFIRMED, BookingStatus.PENDING]),
                Booking.start_time >= datetime.now()
            ).order_by(Booking.start_time)
        )
        bookings = bookings_result.scalars().all()
        
        if not bookings:
            text = "📋 У вас нет предстоящих записей."
        else:
            text = "📋 <b>Ваши предстоящие записи:</b>\n\n"
            from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
            keyboard_buttons = []
            
            for b in bookings:
                # В реальном проекте тут нужны JOIN-ы. Для демо выведем ID услуги/мастера
                text += f"🗓 {b.start_time.strftime('%d.%m.%Y %H:%M')}\n"
                text += f"   Статус: {b.status.value}\n"
                text += f"   ID записи: <code>{b.id}</code>\n\n"
                
                keyboard_buttons.append([InlineKeyboardButton(
                    text=f"❌ Отменить запись от {b.start_time.strftime('%d.%m %H:%M')}", 
                    callback_data=f"cancel_booking_{b.id}"
                )])
            
            keyboard = InlineKeyboardMarkup(inline_keyboard=keyboard_buttons) if keyboard_buttons else None
            if isinstance(event, CallbackQuery):
                await event.message.answer(text, reply_markup=keyboard, parse_mode="HTML")
                await event.answer()
            else:
                await event.answer(text, reply_markup=keyboard, parse_mode="HTML")
            return # Выходим, так как уже отправили сообщение с клавиатурой

    if isinstance(event, CallbackQuery):
        await event.message.answer(text, parse_mode="HTML")
        await event.answer()
    else:
        await event.answer(text, parse_mode="HTML")

@router.callback_query(F.data.startswith("cancel_booking_"))
async def cancel_specific_booking(callback: CallbackQuery):
    booking_id_str = callback.data.replace("cancel_booking_", "")
    try:
        booking_id = uuid.UUID(booking_id_str)
    except ValueError:
        await callback.answer("Ошибка ID", show_alert=True)
        return

    db = await get_db()
    booking = await db.get(Booking, booking_id)
    
    if not booking:
        await callback.answer("Запись не найдена", show_alert=True)
        return

    # Проверка, что запись принадлежит этому пользователю
    client_result = await db.execute(select(Client).where(Client.telegram_user_id == callback.from_user.id))
    client = client_result.scalars().first()
    
    if not client or booking.client_id != client.id:
        await callback.answer("Это не ваша запись!", show_alert=True)
        return

    # Отменяем
    booking.status = BookingStatus.CANCELLED
    await db.commit()
    
    await callback.message.edit_text(f"✅ Запись на {booking.start_time.strftime('%d.%m.%Y %H:%M')} отменена.")
    await callback.answer()

@router.message(F.text == "/history")
async def show_history(message: Message):
    db = await get_db()
    result = await db.execute(select(Client).where(Client.telegram_user_id == message.from_user.id))
    client = result.scalars().first()
    
    if not client:
        await message.answer("История пуста.")
        return

    bookings_result = await db.execute(
        select(Booking).where(
            Booking.client_id == client.id,
            Booking.status.in_([BookingStatus.COMPLETED, BookingStatus.CANCELLED]),
            Booking.start_time < datetime.now()
        ).order_by(Booking.start_time.desc()).limit(10)
    )
    bookings = bookings_result.scalars().all()
    
    if not bookings:
        text = "🕰 У вас пока нет истории посещений."
    else:
        text = "🕰 <b>Последние 10 записей:</b>\n\n"
        for b in bookings:
            status_emoji = "✅" if b.status == BookingStatus.COMPLETED else "❌"
            text += f"{status_emoji} {b.start_time.strftime('%d.%m.%Y %H:%M')} — {b.status.value}\n"
            
    await message.answer(text, parse_mode="HTML")
# Хендлеры для кнопок ReplyKeyboard (без слэша)
@router.message(F.text == "📝 Записаться")
async def btn_book(message: Message, state: FSMContext):
    await start_booking(message, state)

@router.message(F.text == "📋 Мои записи")
async def btn_my_bookings(message: Message, state: FSMContext):
    await show_my_bookings(message, state)

@router.message(F.text == "🕰 История")
async def btn_history(message: Message):
    await show_history(message)

@router.message(F.text == "ℹ️ Помощь")
async def btn_help(message: Message):
    await cmd_help(message)

# --- Кнопки меню (inline-клавиатура): callback-обёртки ---
@router.callback_query(F.data == "history")
async def cb_history(callback: CallbackQuery):
    await show_history(callback.message)
    await callback.answer()

@router.callback_query(F.data == "help")
async def cb_help(callback: CallbackQuery):
    await cmd_help(callback.message)
    await callback.answer()

@router.callback_query(F.data == "start")
async def cb_start(callback: CallbackQuery, state: FSMContext):
    await cmd_start(callback.message, state)
    await callback.answer()
