from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", case_sensitive=False)

    app_env: str = "development"
    app_name: str = "什么值得做"
    app_base_url: str = "http://localhost:5173"
    database_url: str = "sqlite+aiosqlite:///./data/worthit.db"
    session_secret: str = "development-only-change-me"
    cookie_secure: bool = False
    admin_token: str = "local-admin"
    upload_root: str = "./data/uploads"
    upload_max_file_bytes: int = 10 * 1024 * 1024
    upload_max_files: int = 3
    rate_limit_guest_per_day: int = 30
    worker_poll_seconds: float = 0.5
    model_max_retries: int = 2

    ai_provider: str = "none"
    ai_api_key: str = ""
    ai_api_base_url: str = "https://api.moonshot.cn/v1"
    ai_model: str = "kimi-k2.6"
    ai_vision_model: str = "kimi-k2.6"
    prompt_version: str = "1.0"

    search_provider: str = "none"
    search_api_key: str = ""
    search_max_queries: int = 2
    search_max_results: int = 3

    @property
    def ai_configured(self) -> bool:
        return self.ai_provider.lower() in {"openai", "moonshot", "kimi"} and bool(self.ai_api_key)

    @property
    def search_configured(self) -> bool:
        return self.search_provider.lower() == "tavily" and bool(self.search_api_key)

    def ensure_directories(self) -> None:
        Path(self.upload_root).mkdir(parents=True, exist_ok=True)
        if self.database_url.startswith("sqlite"):
            raw = self.database_url.rsplit("///", 1)[-1]
            if raw and raw != ":memory:":
                Path(raw).parent.mkdir(parents=True, exist_ok=True)


settings = Settings()
settings.ensure_directories()
