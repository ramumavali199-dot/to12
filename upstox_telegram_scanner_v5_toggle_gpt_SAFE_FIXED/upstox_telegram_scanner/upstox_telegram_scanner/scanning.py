import pandas as pd
from typing import Dict, Any, List, Optional
from .signals import basic_price_action, volume_oi_filter, greeks_iv_filter
from .upstox import UpstoxClient, map_chain_by_tradingsymbol
import asyncio, json, os, pandas as pd, numpy as np, pytz, datetime as dt
from .config import settings

STATE_PATH = os.path.join(os.path.dirname(__file__), "state.json")

def load_state() -> Dict[str, Any]:
    if os.path.exists(STATE_PATH):
        try:
            return json.load(open(STATE_PATH,"r"))
        except Exception:
            return {}
    return {}

def save_state(s: Dict[str, Any]) -> None:
    json.dump(s, open(STATE_PATH,"w"))

def pick_current_expiry(df: pd.DataFrame, today: Optional[str] = None) -> pd.DataFrame:
    """Auto-select nearest unexpired expiry per underlying+strike+type"""
    d = df.copy()
    d["expiry"] = pd.to_datetime(d["expiry"], errors="coerce")
    now = pd.Timestamp.now(tz="Asia/Kolkata")
    if today:
        now = pd.to_datetime(today).tz_localize("Asia/Kolkata")
    # Make now naive to match naive datetime64[ns] in the DataFrame, then compare dates only
    now = now.tz_localize(None)
    d = d[d["expiry"].dt.normalize() >= now.normalize()]  # keep today or later (date-wise)
    d = d.sort_values(["underlying","tradingsymbol","expiry"])
    # take earliest expiry per (tradingsymbol) to avoid duplicates
    idx = d.groupby("tradingsymbol", as_index=False)["expiry"].idxmin()
    return d.loc[idx].dropna(subset=["expiry"])
async def fetch_candles_and_quote(client: UpstoxClient, instrument_key: str):
    q = await client.get_market_quote([instrument_key])
    # shape may vary; be defensive
    quote = next(iter(q.values()), {}) if isinstance(q, dict) else {}
    candles_raw = await client.get_ohlc(instrument_key, interval="5minute", count=100)
    # normalize candles (assume response with 'data' list of [ts,open,high,low,close,volume])
    candles = []
    for row in candles_raw.get("data", []):
        try:
            candles.append({
                "ts": row[0], "open": float(row[1]), "high": float(row[2]), "low": float(row[3]), "close": float(row[4]), "volume": float(row[5])
            })
        except Exception:
            pass
    return quote, candles

async def scan_once(client: UpstoxClient, instruments_csv_path: str) -> List[Dict[str, Any]]:
    df = pd.read_csv(instruments_csv_path, comment="#")
    df = df.dropna(subset=["instrument_key"])
    df = pick_current_expiry(df)
    # Group by underlying to avoid repeated option-chain calls
    chain_by_underlying = {}
    for und in sorted(df['underlying'].dropna().unique()):
        try:
            ch = await client.get_option_chain(symbol=str(und))
            chain_by_underlying[und] = map_chain_by_tradingsymbol(ch)
        except Exception:
            chain_by_underlying[und] = {}


    state = load_state()
    candidates: List[Dict[str, Any]] = []

    # Process limited set to keep API + billing low
    for _, row in df.iterrows():
        ik = str(row["instrument_key"])
        q, candles = await fetch_candles_and_quote(client, ik)
        if not candles:
            continue
        pa = basic_price_action(candles, atr_break_pct=settings.min_atr_break_pct)
        # previous state
        prev = state.get(ik, {})
        prev_oi = prev.get("oi")
        prev_vol = prev.get("vol")

        curr_oi = q.get("oi") or q.get("open_interest") or 0
        curr_vol = candles[-1]["volume"]

        greeks = {}
        try:
            greeks = chain_by_underlying.get(row.get('underlying'), {}).get(str(row.get('tradingsymbol')), {})
        except Exception:
            greeks = {}
        candles_today = _todays_candles_only(candles)
        vwap_val = compute_vwap(candles_today)
        orb_high, orb_low = compute_orb_levels(candles_today)
        liq = last5_volume(candles_today)
        # Liquidity gate
        is_index = str(row.get('underlying','')).upper() in ('NIFTY','BANKNIFTY','SENSEX','FINNIFTY','MIDSELECT')
        min_liq = settings.min_5m_volume_index if is_index else settings.min_5m_volume_stock
        if liq < min_liq:
            state[ik] = {'oi': curr_oi, 'vol': curr_vol}
            continue

        # Price action + OI/Volume
        if pa and volume_oi_filter(prev_oi, curr_oi, prev_vol, curr_vol, settings.min_oi_pct_change, settings.min_volume_surge):
            if not greeks_iv_filter(pa['side'], greeks, settings.min_iv, settings.max_iv, settings.min_delta_mag, settings.min_gamma, settings.min_theta_abs, settings.min_vega):
                # Skip if greeks/iv do not meet filters
                state[ik] = {'oi': curr_oi, 'vol': curr_vol}
                continue

            ltp = q.get("last_traded_price") or q.get("ltp") or 0
            oi_change_pct = round(((curr_oi - prev_oi)/prev_oi*100.0),2) if prev_oi else None
            vol_surge = round((curr_vol / prev_vol),2) if prev_vol else None
            # Determine signal type with VWAP & ORB
            signal_type = 'Breakout' if pa['side']=='CE' else 'Breakdown'
            if vwap_val is not None:
                if pa['side']=='CE' and (candles_today[-1]['close'] >= vwap_val):
                    signal_type += ' + VWAP-Above'
                if pa['side']=='PE' and (candles_today[-1]['close'] <= vwap_val):
                    signal_type += ' + VWAP-Below'
            if orb_high and orb_low:
                lastc = candles_today[-1]['close']
                if pa['side']=='CE' and lastc > orb_high:
                    signal_type += ' + ORB-High-Break'
                if pa['side']=='PE' and lastc < orb_low:
                    signal_type += ' + ORB-Low-Break'

            candidates.append({
                "greeks": greeks,
                "vwap": vwap_val,
                "orb_high": orb_high,
                "orb_low": orb_low,
                "signal_type": signal_type,
                "underlying": row.get("underlying"),
                "tradingsymbol": row.get("tradingsymbol"),
                "instrument_key": ik,
                "side_hint": pa["side"],
                "price_action_reason": pa["reason"],
                "ltp": ltp,
                "oi_change_pct": oi_change_pct,
                "volume_surge": vol_surge,
            })

        # update state
        state[ik] = {"oi": curr_oi, "vol": curr_vol}

    save_state(state)
    return candidates


def _todays_candles_only(candles, tz="Asia/Kolkata"):
    """Return only today's candles, tz-safe (IST)."""
    if not candles:
        return []
    today = dt.datetime.now(pytz.timezone(tz)).date()
    out = []
    for c in candles:
        try:
            ts = pd.to_datetime(c.get("ts"), errors="coerce")
            if ts is pd.NaT:
                continue
            if ts.tzinfo is None:
                ts = ts.tz_localize(tz)
            else:
                ts = ts.tz_convert(tz)
            if ts.date() == today:
                out.append(c)
        except Exception:
            # if ts bad, skip
            continue
    return out
def compute_vwap(candles_today):
    # candles with keys: open, high, low, close, volume
    if not candles_today:
        return None
    pv = 0.0
    vol = 0.0
    for c in candles_today:
        tp = (float(c["high"]) + float(c["low"]) + float(c["close"])) / 3.0
        v = float(c.get("volume", 0.0))
        pv += tp * v
        vol += v
    return (pv / vol) if vol > 0 else None

def compute_orb_levels(candles_today, tz="Asia/Kolkata"):
    """15-min ORB: 09:15–09:30 IST, tz-safe."""
    if not candles_today:
        return None, None
    tzinfo = pytz.timezone(tz)
    start = dt.datetime.now(tzinfo).replace(hour=9, minute=15, second=0, microsecond=0)
    end = dt.datetime.now(tzinfo).replace(hour=9, minute=30, second=0, microsecond=0)
    hh, ll = None, None
    for c in candles_today:
        ts = pd.to_datetime(c.get("ts"), errors="coerce")
        if pd.isna(ts):
            continue
        if ts.tzinfo is None:
            ts = ts.tz_localize(tzinfo)
        else:
            ts = ts.tz_convert(tzinfo)
        if start <= ts <= end:
            hi, lo = float(c["high"]), float(c["low"])
            hh = max(hh, hi) if hh is not None else hi
            ll = min(ll, lo) if ll is not None else lo
    return hh, ll
def last5_volume(candles_today):
    if not candles_today:
        return 0
    return float(candles_today[-1].get("volume", 0.0))