from pydantic_settings import BaseSettings
from typing import List


class Settings(BaseSettings):
    DATABASE_URL: str = "postgresql+asyncpg://litesoc:litesoc@localhost:5432/litesoc"
    REDIS_URL: str = "redis://localhost:6379/0"
    ELASTICSEARCH_URL: str = "http://localhost:9200"
    SECRET_KEY: str = "change-me-in-production"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 480
    ALGORITHM: str = "HS256"
    API_V1_PREFIX: str = "/api/v1"
    PROJECT_NAME: str = "LiteSOC"
    CORS_ORIGINS: List[str] = ["http://localhost:3000"]
    CELERY_BROKER_URL: str = "redis://localhost:6379/1"

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()
