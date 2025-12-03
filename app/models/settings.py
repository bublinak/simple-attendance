from sqlalchemy import Column, Integer, String, DateTime
from datetime import datetime

from app.database import Base


class SystemSettings(Base):
    """System-wide settings (singleton table)"""
    __tablename__ = "system_settings"
    
    id = Column(Integer, primary_key=True, default=1)
    currency = Column(String(10), default="CZK")  # CZK, EUR, USD, etc.
    currency_symbol = Column(String(5), default="Kč")
    language = Column(String(10), default="cs")  # cs, en
    date_format = Column(String(20), default="%d.%m.%Y")  # Czech: DD.MM.YYYY
    time_format = Column(String(20), default="%H:%M")
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
