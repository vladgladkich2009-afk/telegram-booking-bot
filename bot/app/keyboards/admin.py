from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.filters.callback_data import CallbackData

# Фабрика коллбэков для админки
class AdminServiceCallback(CallbackData, prefix="admin_service"):
    action: str # "delete", "edit"
    service_id: str

def get_admin_menu_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="📅 Записи на сегодня", callback_data="admin_bookings_today"))
    builder.row(InlineKeyboardButton(text="🛎 Управление услугами", callback_data="admin_services"))
    builder.row(InlineKeyboardButton(text="👥 Управление сотрудниками", callback_data="admin_employees"))
    builder.row(InlineKeyboardButton(text="👤 Клиенты", callback_data="admin_clients"))
    return builder.as_markup()

def get_services_admin_keyboard(services: list) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for service in services:
        builder.row(InlineKeyboardButton(
            text=f"🗑 {service.name} ({service.price}₽)", 
            callback_data=AdminServiceCallback(action="delete", service_id=str(service.id)).pack()
        ))
    builder.row(InlineKeyboardButton(text="➕ Добавить новую услугу", callback_data="admin_add_service"))
    builder.row(InlineKeyboardButton(text="🔙 Назад в меню", callback_data="admin_menu"))
    return builder.as_markup()

def get_back_to_admin_menu_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="🔙 В админ-меню", callback_data="admin_menu"))
    return builder.as_markup()