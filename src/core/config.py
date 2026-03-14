from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = Field(..., alias="DATABASE_URL")
    rabbitmq_url: str = Field(
        "amqp://guest:guest@localhost:5672/", alias="RABBITMQ_URL"
    )
    storage_path: str = Field("/data/videos", alias="STORAGE_PATH")
    frames_per_second: int = Field(1, alias="FRAMES_PER_SECOND")
    worker_timeout_seconds: int = Field(120, alias="WORKER_TIMEOUT_SECONDS")
    prefetch_count: int = Field(10, alias="PREFETCH_COUNT")
    log_level: str = Field("INFO", alias="LOG_LEVEL")
    metrics_port: int = Field(8001, alias="METRICS_PORT")

    model_config = {"env_file": ".env", "populate_by_name": True}


settings = Settings()
