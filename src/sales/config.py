from datetime import date, timedelta

START = date(2013, 1, 1)
WINDOWS = tuple(
    (d - timedelta(days=1), d, d + timedelta(days=47))
    for d in (date(2015, 1, 21) + timedelta(days=48 * i) for i in range(5))
)
CV, TEST, FUTURE = WINDOWS[:3], WINDOWS[3], WINDOWS[4]
CALENDAR_END = date(2015, 12, 31)
SEED = 42


def settings():
    from pydantic_settings import BaseSettings, SettingsConfigDict

    class Settings(BaseSettings):
        model_config = SettingsConfigDict(env_file=".env", extra="ignore")
        mysql_user: str
        mysql_password: str
        mysql_host: str = "127.0.0.1"
        mysql_database: str = "sales_forecast"
        mysql_port: int = 3306

    return Settings()
