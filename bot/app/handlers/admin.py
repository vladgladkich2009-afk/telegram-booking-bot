from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from sqlalchemy import select, delete
from datetime import datetime

from app.core.config import settings
from app.core.database import get_session
from app.models.models import Service, Booking, BookingStatus, Client
from app.states import AdminStates
from app.keyboards.admin import (
    AdminServiceCallback,
    get_admin_menu_keyboard, get_services_admin_keyboard, get_back_to_admin_menu_keyboard
)

router = Router()

# --- Проверка прав администратора ---
def is_admin(user_id: int) -> bool:
    return str(user_id) == settings.ADMIN_TELEGRAM_ID

# --- Команда /admin ---
@router.message(F.text == "/admin")
async def cmd_admin(message: Message):
    if not is_admin(message.from_user.id):
        await message.answer("⛔️ У вас нет прав администратора.")
        return
    
    await message.answer(
        "👨‍💼 <b>Панель администратора</b>\nВыберите раздел:",
        reply_markup=get_admin_menu_keyboard(),
        parse_mode="HTML"
    )

# --- Кнопка возврата в меню ---
@router.callback_query(F.data == "admin_menu")
async def admin_menu_callback(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text(
        "👨‍💼 <b>Панель администратора</b>\nВыберите раздел:",
        reply_markup=get_admin_menu_keyboard(),
        parse_mode="HTML"
    )
    await callback.answer()

# --- Просмотр записей на сегодня ---
@router.callback_query(F.data == "admin_bookings_today")
async def view_today_bookings(callback: CallbackQuery):
    if not is_admin(callback.from_user.id): return
    
    async for db in get_session():
        today_start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        today_end = datetime.now().replace(hour=23, minute=59, second=59)
        
        # Получаем записи на сегодня
        result = await db.execute(
            select(Booking).where(
                Booking.start_time >= today_start,
                Booking.start_time <= today_end,
                Booking.status != BookingStatus.CANCELLED
            )
        )
        bookings = result.scalars().all()
        
        if not bookings:
            text = "📅 На сегодня записей нет."
        else:
            text = f"📅 <b>Записи на сегодня ({len(bookings)}):</b>\n\n"
            for b in bookings:
                # В реальном проекте тут нужно делать join с Client, Employee, Service
                # Для демо просто выведем ID и время
                text += f"⏰ {b.start_time.strftime('%H:%M')} | Статус: {b.status.value}\n"
                
        await callback.message.edit_text(text, reply_markup=get_back_to_admin_menu_keyboard(), parse_mode="HTML")
    await callback.answer()

# --- Управление услугами (Список) ---
@router.callback_query(F.data == "admin_services")
async def admin_services_list(callback: CallbackQuery):
    if not is_admin(callback.from_user.id): return
    
    async for db in get_session():
        result = await db.execute(select(Service))
        services = result.scalars().all()
        
        text = "🛎 <b>Список услуг:</b>\n" if services else "🛎 Услуг пока нет."
        await callback.message.edit_text(text, reply_markup=get_services_admin_keyboard(services), parse_mode="HTML")
    await callback.answer()

# --- Добавление услуги: Шаг 1 (Название) ---
@router.callback_query(F.data == "admin_add_service")
async def start_add_service(callback: CallbackQuery, state: FSMContext):
    await state.set_state(AdminStates.waiting_for_service_name)
    await callback.message.edit_text(
        "➕ <b>Добавление новой услуги</b>\n\nШаг 1/3: Введите название услуги:",
        reply_markup=get_back_to_admin_menu_keyboard(),
        parse_mode="HTML"
    )
    await callback.answer()

@router.message(AdminStates.waiting_for_service_name)
async def process_service_name(message: Message, state: FSMContext):
    await state.update_data(name=message.text)
    await state.set_state(AdminStates.waiting_for_service_price)
    await message.answer("Шаг 2/3: Введите цену (целое число):")

@router.message(AdminStates.waiting_for_service_price)
async def process_service_price(message: Message, state: FSMContext):
    try:
        price = int(message.text)
        await state.update_data(price=price)
        await state.set_state(AdminStates.waiting_for_service_duration)
        await message.answer("Шаг 3/3: Введите длительность в минутах (например, 60):")
    except ValueError:
        await message.answer("❌ Ошибка: цена должна быть числом. Попробуйте еще раз:")

@router.message(AdminStates.waiting_for_service_duration)
async def process_service_duration(message: Message, state: FSMContext):
    try:
        duration = int(message.text)
        data = await state.get_data()
        
        async for db in get_session():
            new_service = Service(
                name=data['name'],
                price=data['price'],
                duration_minutes=duration
            )
            db.add(new_service)
            await db.commit()
            
        await state.clear()
        await message.answer(
            f"✅ Услуга <b>{data['name']}</b> успешно добавлена!",
            reply_markup=get_admin_menu_keyboard(),
            parse_mode="HTML"
        )
    except ValueError:
        await message.answer("❌ Ошибка: длительность должна быть числом. Попробуйте еще раз:")

# --- Удаление услуги ---
@router.callback_query(AdminServiceCallback.filter(F.action == "delete"))
async def delete_service(callback: CallbackQuery, callback_data: AdminServiceCallback):
    if not is_admin(callback.from_user.id): return
    
    async for db in get_session():
        await db.execute(delete(Service).where(Service.id == callback_data.service_id))
        await db.commit()
        
    await callback.message.edit_text("🗑 Услуга удалена.", reply_markup=get_services_admin_keyboard([])) # В реальности нужно заново запросить список
    await callback.answer()