from datetime import datetime, date
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder

# --- Главное меню ---

def get_start_keyboard() -> InlineKeyboardMarkup:
    """Клавиатура главного меню."""
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="📝 Записаться", callback_data="book"))
    builder.row(InlineKeyboardButton(text="📋 Мои записи", callback_data="my_bookings"))
    builder.row(InlineKeyboardButton(text="🕰 История", callback_data="history"))
    builder.row(InlineKeyboardButton(text="ℹ️ Помощь", callback_data="help"))
    return builder.as_markup()


# --- Шаг 1: Выбор услуги ---

def get_services_keyboard(services: list) -> InlineKeyboardMarkup:
    """Клавиатура со списком услуг. Формат коллбэка: service:{id}"""
    builder = InlineKeyboardBuilder()
    for service in services:
        builder.row(InlineKeyboardButton(
            text=f"🛎 {service.name} ({service.price}₽)", 
            callback_data=f"service:{service.id}"
        ))
    return builder.as_markup()


# --- Шаг 2: Выбор мастера ---

def get_employees_keyboard(employees: list) -> InlineKeyboardMarkup:
    """Клавиатура со списком мастеров. Формат коллбэка: employee:{id}"""
    builder = InlineKeyboardBuilder()
    for employee in employees:
        builder.row(InlineKeyboardButton(
            text=f"👨‍🔧 {employee.name}", 
            callback_data=f"employee:{employee.id}"
        ))
    return builder.as_markup()


# --- Шаг 3: Выбор даты ---

def get_dates_keyboard(dates: list) -> InlineKeyboardMarkup:
    """Клавиатура с датами на неделю. Формат коллбэка: date:{YYYY-MM-DD}"""
    builder = InlineKeyboardBuilder()
    
    # Словарь для красивого отображения дней недели
    weekdays = {0: "Пн", 1: "Вт", 2: "Ср", 3: "Чт", 4: "Пт", 5: "Сб", 6: "Вс"}
    
    for d in dates:
        # Если d - это объект date или datetime
        if isinstance(d, datetime):
            d = d.date()
            
        day_name = weekdays[d.weekday()]
        button_text = f"📅 {d.strftime('%d.%m')} ({day_name})"
        
        builder.add(InlineKeyboardButton(
            text=button_text, 
            callback_data=f"date:{d.isoformat()}"
        ))
        
    # Располагаем по 2 кнопки в ряд
    builder.adjust(2)
    return builder.as_markup()


# --- Шаг 4: Выбор времени ---

def get_times_keyboard(times: list) -> InlineKeyboardMarkup:
    """Клавиатура со свободными слотами. Формат коллбэка: time:{ISO формат}"""
    builder = InlineKeyboardBuilder()
    for t in times:
        # t - это объект datetime
        button_text = f"⏰ {t.strftime('%H:%M')}"
        builder.add(InlineKeyboardButton(
            text=button_text, 
            callback_data=f"time:{t.isoformat()}"
        ))
        
    # Располагаем по 3 кнопки в ряд
    builder.adjust(3)
    return builder.as_markup()


# --- Подтверждение / Отмена ---

def get_cancel_keyboard() -> InlineKeyboardMarkup:
    """Клавиатура подтверждения или отмены действия."""
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="✅ Да, записать", callback_data="confirm_yes"))
    builder.row(InlineKeyboardButton(text="❌ Отмена", callback_data="cancel_booking"))
    return builder.as_markup()


def get_back_to_start_keyboard() -> InlineKeyboardMarkup:
    """Кнопка возврата в главное меню."""
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="🔙 В главное меню", callback_data="start"))
    return builder.as_markup()