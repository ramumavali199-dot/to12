import pytz, datetime as dt
from typing import Optional

def now_ist(tz_name: str = "Asia/Kolkata") -> dt.datetime:
    return dt.datetime.now(pytz.timezone(tz_name))

def is_market_hours(tz_name: str = "Asia/Kolkata") -> bool:
    t = now_ist(tz_name)
    # NSE hours approx 09:15–15:30 IST Mon–Fri
    if t.weekday() >= 5:  # Sat/Sun
        return False
    start = t.replace(hour=9, minute=15, second=0, microsecond=0)
    end = t.replace(hour=15, minute=30, second=0, microsecond=0)
    return start <= t <= end
