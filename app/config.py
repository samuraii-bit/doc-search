from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    postgres_dsn: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/docsearch"
    es_url: str = "http://localhost:9200"
    es_index: str = "documents"


settings = Settings()
