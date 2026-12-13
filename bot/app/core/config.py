from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")
    
    BOT_TOKEN: str
    # URL базы данных (тот же, что и в backend/.env)
    DATABASE_URL: str = "postgresql+asyncpg://booking_user:booking_pass@localhost:5432/booking_db".  
    ADMIN_TELEGRAM_ID: str 
    
settings = Settings()