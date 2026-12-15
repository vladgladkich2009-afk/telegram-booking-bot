# Telegram Booking Bot

Бот для онлайн-записи клиентов. Клиент выбирает услугу, мастера, дату и время. Админ управляет услугами и смотрит записи на день.

## Стек

- Python 3.11, aiogram 3
- FastAPI (админка)
- PostgreSQL 16 + SQLAlchemy async + asyncpg
- APScheduler (напоминания за день и за час)
- Docker Compose (bot, backend, postgres)

## Запуск

    cp .env.example .env
    # заполнить BOT_TOKEN, ADMIN_TELEGRAM_ID, пароли БД
    docker compose up -d --build

После старта написать боту /start.

## Структура

    telegram-booking-bot/
    ├── bot/              aiogram-бот: handlers, keyboards, states, services, models
    ├── backend/          FastAPI-админка: routers, schemas, services
    ├── docker-compose.yml
    ├── .env.example
    └── README.md

## Что умеет

- Пошаговая запись через FSM: услуга → мастер → дата → время → подтверждение
- Расчёт свободных слотов по графику мастера (шаг 30 мин, проверка пересечений)
- Отмена записи, история посещений
- Админ-панель: CRUD услуг, записи на сегодня
- Разграничение прав по ADMIN_TELEGRAM_ID

## Про сеть на VPS

Docker-bridge на хостинге резал TLS-пакеты (ошибка `Network is unreachable` / `timed out` при рабочем curl с хоста). Поэтому бот переведён в `network_mode: host`, а `DATABASE_URL` указывает на `localhost` вместо имени сервиса `postgres`.

На машине с нормальной Docker-сетью: убери `network_mode: host` из compose и верни `@postgres:5432` в `.env` — тогда всё разворачивается из коробки.

## Секреты

`.env` в `.gitignore`. В коде только плейсхолдеры (`booking_pass` и т.п.), реальные значения подставляет `pydantic-settings` из `.env`.
