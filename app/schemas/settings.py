from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class SystemSettingsBase(BaseModel):
    currency: str = "CZK"
    currency_symbol: str = "Kč"
    language: str = "cs"
    date_format: str = "%d.%m.%Y"
    time_format: str = "%H:%M"


class SystemSettingsUpdate(BaseModel):
    currency: Optional[str] = None
    currency_symbol: Optional[str] = None
    language: Optional[str] = None
    date_format: Optional[str] = None
    time_format: Optional[str] = None


class SystemSettings(SystemSettingsBase):
    id: int
    updated_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


# Available currencies
CURRENCIES = [
    {"code": "CZK", "symbol": "Kč", "name_en": "Czech Koruna", "name_cs": "Česká koruna"},
    {"code": "EUR", "symbol": "€", "name_en": "Euro", "name_cs": "Euro"},
    {"code": "USD", "symbol": "$", "name_en": "US Dollar", "name_cs": "Americký dolar"},
    {"code": "GBP", "symbol": "£", "name_en": "British Pound", "name_cs": "Britská libra"},
    {"code": "PLN", "symbol": "zł", "name_en": "Polish Zloty", "name_cs": "Polský zlotý"},
]

# Available languages
LANGUAGES = [
    {"code": "cs", "name_en": "Czech", "name_cs": "Čeština"},
    {"code": "en", "name_en": "English", "name_cs": "Angličtina"},
]
