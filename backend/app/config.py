from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All configuration lives here and is read from the environment / .env file."""

    model_config = SettingsConfigDict(env_file=".env")

    database_url: str
    redis_url: str = "redis://localhost:6379/0"
    hold_seconds: int = 300  # how long a student can hold a seat while checking out
    secret_key: str
    access_token_minutes: int = 60


settings = Settings()