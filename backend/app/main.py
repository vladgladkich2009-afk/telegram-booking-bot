from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api import endpoints # <-- Добавляем импорт

app = FastAPI(
    title="Booking Bot API",
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # Для демо можно открыть все, потом сузим
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Подключаем маршруты
app.include_router(endpoints.router, prefix="/api/v1", tags=["Booking API"])

@app.get("/health")
async def health_check():
    return {"status": "ok", "service": "booking-backend"}