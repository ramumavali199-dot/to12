from pydantic import BaseModel, Field
from typing import List
import os

class Settings(BaseModel):
    upstox_access_token: str = Field(default_factory=lambda: os.getenv("UPSTOX_ACCESS_TOKEN",""))
    upstox_api_key: str = Field(default_factory=lambda: os.getenv("UPSTOX_API_KEY",""))
    telegram_bot_token: str = Field(default_factory=lambda: os.getenv("TELEGRAM_BOT_TOKEN",""))
    telegram_chat_ids: List[str] = Field(default_factory=lambda: [x.strip() for x in os.getenv("TELEGRAM_CHAT_ID","").split(",") if x.strip()])
    openai_api_key: str = Field(default_factory=lambda: os.getenv("OPENAI_API_KEY",""))
    openai_model: str = Field(default_factory=lambda: os.getenv("OPENAI_MODEL","gpt-5-thinking"))
    scan_interval_minutes: int = int(os.getenv("SCAN_INTERVAL_MINUTES","5"))
    timezone: str = os.getenv("TIMEZONE","Asia/Kolkata")
    universe: List[str] = Field(default_factory=lambda: [x.strip() for x in os.getenv("UNIVERSE","NIFTY50,SENSEX,MIDSELECT,NIFTY_TOP50").split(",") if x.strip()])
    min_volume_surge: float = float(os.getenv("MIN_VOLUME_SURGE","1.8"))
    min_oi_pct_change: float = float(os.getenv("MIN_OI_PCT_CHANGE","5"))
    min_atr_break_pct: float = float(os.getenv("MIN_ATR_BREAK_PCT","0.25"))
    min_confidence: float = float(os.getenv("MIN_CONFIDENCE","0.55"))
    alert_only: bool = os.getenv("ALERT_ONLY","true").lower() in ("1","true","yes")
    min_5m_volume_index: int = int(os.getenv("MIN_5M_VOLUME_INDEX","1000"))
    min_5m_volume_stock: int = int(os.getenv("MIN_5M_VOLUME_STOCK","500"))
    # Greeks / IV filters
    min_iv: float = float(os.getenv("MIN_IV","0"))
    max_iv: float = float(os.getenv("MAX_IV","500"))
    min_delta_mag: float = float(os.getenv("MIN_DELTA_MAG","0.15"))
    min_gamma: float = float(os.getenv("MIN_GAMMA","0.0"))
    min_theta_abs: float = float(os.getenv("MIN_THETA_ABS","0.0"))
    min_vega: float = float(os.getenv("MIN_VEGA","0.0"))

settings = Settings()
