import logging
from datetime import datetime, timedelta
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.models import Booking, Notification, NotificationType, NotificationStatus, Employee, Client, Service, BookingStatus
from app.core.database import async_session

logger = logging.getLogger(__name__)

async def send_message_to_user(bot, user_id: int, text: str):
    """Безопасная отправка сообщения пользователю."""
    try:
        await bot.send_message(chat_id=user_id, text=text, parse_mode="HTML")
        return True
    except Exception as e:
        logger.error(f"Не удалось отправить сообщение пользователю {user_id}: {e}")
        return False

async def check_and_send_reminders(bot):
    """
    Главная функция планировщика. 
    Ищет записи, для которых нужно отправить напоминание (за 24ч и за 1ч).
    Запускается каждые 10 минут.
    """
    async with async_session() as db:
        now = datetime.now()
        
        # 1. Напоминания за 24 часа (окно с 23:50 до 24:10 от целевого времени)
        target_24h_start = now + timedelta(hours=23, minutes=50)
        target_24h_end = now + timedelta(hours=24, minutes=10)
        
        # 2. Напоминания за 1 час
        target_1h_start = now + timedelta(minutes=50)
        target_1h_end = now + timedelta(minutes=70)

        # Получаем все активные записи (CONFIRMED)
        result = await db.execute(
            select(Booking).where(Booking.status == BookingStatus.CONFIRMED)
        )
        bookings = result.scalars().all()

        for booking in bookings:
            # Получаем связанные данные (в реальном проекте лучше использовать join или lazy loading)
            client_result = await db.execute(select(Client).where(Client.id == booking.client_id))
            client = client_result.scalars().first()
            
            service_result = await db.execute(select(Service).where(Service.id == booking.service_id))
            service = service_result.scalars().first()

            if not client or not service:
                continue

            # --- Логика 24 часа ---
            if target_24h_start <= booking.start_time <= target_24h_end:
                # Проверяем, не отправляли ли уже
                notif_result = await db.execute(
                    select(Notification).where(
                        Notification.booking_id == booking.id,
                        Notification.type == NotificationType.REMINDER_24H
                    )
                )
                existing_notif = notif_result.scalars().first()

                if not existing_notif:
                    text = (
                        f"🔔 <b>Напоминание о записи!</b>\n\n"
                        f"Здравствуйте, {client.name}!\n"
                        f"Напоминаем, что завтра в {booking.start_time.strftime('%H:%M')} у вас запись.\n"
                        f"🛎 Услуга: {service.name}\n"
                        f"Ждем вас!"
                    )
                    success = await send_message_to_user(bot, client.telegram_user_id, text)
                    
                    # Сохраняем факт отправки
                    new_notif = Notification(
                        booking_id=booking.id,
                        type=NotificationType.REMINDER_24H,
                        status=NotificationStatus.SENT if success else NotificationStatus.FAILED,
                        sent_at=now
                    )
                    db.add(new_notif)

            # --- Логика 1 часа ---
            if target_1h_start <= booking.start_time <= target_1h_end:
                notif_result = await db.execute(
                    select(Notification).where(
                        Notification.booking_id == booking.id,
                        Notification.type == NotificationType.REMINDER_1H
                    )
                )
                existing_notif = notif_result.scalars().first()

                if not existing_notif:
                    text = (
                        f"⏰ <b>Запись через час!</b>\n\n"
                        f"{client.name}, ваша запись на {booking.start_time.strftime('%H:%M')} совсем скоро.\n"
                        f"Если планы изменились, пожалуйста, отмените запись заранее."
                    )
                    success = await send_message_to_user(bot, client.telegram_user_id, text)
                    
                    new_notif = Notification(
                        booking_id=booking.id,
                        type=NotificationType.REMINDER_1H,
                        status=NotificationStatus.SENT if success else NotificationStatus.FAILED,
                        sent_at=now
                    )
                    db.add(new_notif)

        await db.commit()

async def notify_employee_about_new_booking(bot, booking: Booking):
    """Отправляет уведомление мастеру о новой записи."""
    async with async_session() as db:
        emp_result = await db.execute(select(Employee).where(Employee.id == booking.employee_id))
        employee = emp_result.scalars().first()
        
        client_result = await db.execute(select(Client).where(Client.id == booking.client_id))
        client = client_result.scalars().first()

        service_result = await db.execute(select(Service).where(Service.id == booking.service_id))
        service = service_result.scalars().first()

        if employee and employee.telegram_id:
            text = (
                f"🔔 <b>Новая запись!</b>\n\n"
                f"👤 Клиент: {client.name} (ID: {client.telegram_user_id})\n"
                f"🛎 Услуга: {service.name}\n"
                f"📅 Время: {booking.start_time.strftime('%d.%m.%Y %H:%M')}"
            )
            await send_message_to_user(bot, employee.telegram_id, text)