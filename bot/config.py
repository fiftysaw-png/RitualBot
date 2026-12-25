from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8"
    )

    bot_token: str
    admin_telegram_id: int
    database_url: str = (
        "postgresql+asyncpg://ritual:ritual@localhost:5432/ritual_bot"
    )
    # Optional proxy (VPN/Clash/V2Ray):
    # socks5://127.0.0.1:1080 or http://127.0.0.1:8080
    bot_proxy: str | None = None
    bot_username: str = "RitualBot_bot"
    # Час (0–23) для напоминаний и отчёта по Томску (Asia/Tomsk, UTC+7)
    scheduler_hour: int = 9
    # 0=пн … 6=вс — день еженедельного Excel-отчёта
    export_weekday: int = 0


settings = Settings()
