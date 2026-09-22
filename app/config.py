from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    telegram_bot_token: str
    remilia_client_id: str
    remilia_redirect_uri: str = "http://localhost:8000/callback"
    server_host: str = "0.0.0.0"
    server_port: int = 8000
    database_url: str = "sqlite+aiosqlite:///./remibot.db"

    # RemiliaNET OIDC Endpoints
    remilia_auth_url: str = "https://www.remilia.net/oidc/realms/remilia/protocol/openid-connect/auth"
    remilia_token_url: str = "https://www.remilia.net/oidc/realms/remilia/protocol/openid-connect/token"
    remilia_api_me_url: str = "https://www.remilia.net/api/v1/me"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )


settings = Settings()
