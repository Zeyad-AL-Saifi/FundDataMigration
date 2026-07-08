from datetime import date
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    oracle_user: str = ""
    oracle_password: str = ""
    oracle_dsn: str = ""
    max_payment_date: date = date(2026, 5, 31)

    payed_by_user_id: int = 0
    curr_id: int = 2
    trans_master_no: int = 0
    curr_price: float = 1.0
    early_payment_flag_text: str = "خصم سداد مبكر"
    funds_sheet_name: str = "Funds"


@lru_cache
def get_settings() -> Settings:
    return Settings()
