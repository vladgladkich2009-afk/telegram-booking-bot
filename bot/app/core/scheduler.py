from apscheduler.schedulers.asyncio import AsyncIOScheduler
from app.services.notify_service import check_and_send_reminders

scheduler = AsyncIOScheduler()

def start_scheduler(bot):
    """Запускает планировщик задач."""
    # Передаем bot в задачу через kwargs
    scheduler.add_job(
        check_and_send_reminders, 
        'interval', 
        minutes=10, # Проверка каждые 10 минут
        kwargs={'bot': bot},
        id='check_reminders',
        replace_existing=True
    )
    scheduler.start()
    print("⏰ Планировщик уведомлений запущен.")

def stop_scheduler():
    if scheduler.running:
        scheduler.shutdown()