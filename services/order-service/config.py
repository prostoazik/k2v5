import os
from pydantic_settings import BaseSettings
import sys

print("config loaded", file=sys.stderr)

class Settings(BaseSettings):
    # PostgreSQL
    POSTGRES_HOST: str = os.getenv("POSTGRES_HOST", "localhost")
    POSTGRES_USER: str = os.getenv("POSTGRES_USER", "postgres")
    POSTGRES_PASSWORD: str = os.getenv("POSTGRES_PASSWORD", "postgres")
    POSTGRES_DB: str = os.getenv("POSTGRES_DB", "order_db")
    POSTGRES_PORT: int = int(os.getenv("POSTGRES_PORT", 5432))
    
    # Kafka
    KAFKA_BROKER: str = os.getenv("KAFKA_BROKER", "localhost:9092")
    
    # App
    APP_NAME: str = "Order Service"
    APP_VERSION: str = "1.0.0"
    
    @property
    def DATABASE_URL(self) -> str:
        return f"postgresql://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"


settings = Settings()
