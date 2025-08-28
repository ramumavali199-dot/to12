from typing import Dict, Any, List, Tuple, Optional
import numpy as np

def atr(prices: List[Tuple[float,float,float]]) -> float:
    # prices: list of (high, low, close)
    if len(prices) < 2:
        return 0.0
    trs = []
    prev_close = prices[0][2]
    for h,l,c in prices[1:]:
        trs.append(max(h-l, abs(h - prev_close), abs(l - prev_close)))
        prev_close = c
    return float(np.mean(trs)) if trs else 0.0

def basic_price_action(candles: List[Dict[str, float]], atr_break_pct: float) -> Optional[Dict[str, Any]]:
    # expects latest candles in chronological order (oldest -> newest)
    if len(candles) < 4:
        return None
    highs = [c["high"] for c in candles[-4:-1]]
    lows = [c["low"] for c in candles[-4:-1]]
    last = candles[-1]
    # breakout logic
    if last["close"] > max(highs):
        return {"side": "CE", "reason": "5m breakout above recent highs"}
    if last["close"] < min(lows):
        return {"side": "PE", "reason": "5m breakdown below recent lows"}
    return None

def volume_oi_filter(prev_oi: Optional[float], curr_oi: Optional[float], prev_vol: Optional[float], curr_vol: Optional[float],
                     min_oi_pct: float, min_vol_surge: float) -> bool:
    try:
        oi_ok = prev_oi and curr_oi and ( (curr_oi - prev_oi) / max(prev_oi,1) * 100.0 >= min_oi_pct )
        vol_ok = prev_vol and curr_vol and ( curr_vol / max(prev_vol,1) >= min_vol_surge )
        return bool(oi_ok) or bool(vol_ok)
    except Exception:
        return False


def greeks_iv_filter(side_hint: str, greeks: dict, min_iv: float, max_iv: float, min_delta_mag: float, min_gamma: float, min_theta_abs: float, min_vega: float) -> bool:
    if not greeks:
        return False
    iv = greeks.get("iv")
    delta = greeks.get("delta")
    gamma = greeks.get("gamma")
    theta = greeks.get("theta")
    vega = greeks.get("vega")

    # Basic sanity
    if iv is None or delta is None:
        return False
    if not (min_iv <= iv <= max_iv):
        return False
    if abs(delta) < min_delta_mag:
        return False
    if gamma is not None and gamma < min_gamma:
        return False
    if theta is not None and abs(theta) < min_theta_abs:
        return False
    if vega is not None and vega < min_vega:
        return False

    # Side consistency (optional): CE tends to positive delta, PE negative
    if side_hint == "CE" and delta < 0:
        return False
    if side_hint == "PE" and delta > 0:
        return False
    return True
