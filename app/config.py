from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    app_host: str = "127.0.0.1"
    app_port: int = 8000
    log_level: str = "INFO"

    linkedin_client_id: str = ""
    linkedin_client_secret: str = ""
    linkedin_redirect_uri: str = "http://localhost:8000/oauth/linkedin/callback"
    linkedin_scopes: str = "openid profile email w_member_social"
    linkedin_api_version: str = ""

    app_secret_key: str = ""
    token_store_path: str = "data/linkedin_tokens.enc"
    database_path: str = "data/linkedin_mcp.db"
    media_dir: str = "data/media"

    @property
    def scopes(self) -> list[str]:
        return self.linkedin_scopes.split()


@lru_cache
def get_settings() -> Settings:
    return Settings()
