from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./fatemap.db"
    redis_url: str | None = None
    neo4j_uri: str | None = None
    neo4j_user: str = "neo4j"
    neo4j_password: str = "fatemap-grn"
    weaviate_url: str | None = None
    llm_base_url: str | None = None
    llm_api_key: str | None = None
    llm_model: str = "gpt-4o-mini"
    dev_api_key: str = "fmap_demo_dev"
    bootstrap_examples: bool = True
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"


def load_settings() -> Settings:
    return Settings()
