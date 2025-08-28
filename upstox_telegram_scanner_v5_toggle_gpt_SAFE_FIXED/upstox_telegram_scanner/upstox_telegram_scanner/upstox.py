import aiohttp, asyncio
from typing import Dict, Any, List, Optional
from tenacity import retry, stop_after_attempt, wait_exponential

BASE_URL = "https://api.upstox.com/v2"  # v2 for REST; adjust if using v3 where needed

class UpstoxClient:
    def __init__(self, access_token: str, api_key: str):
        self.access_token = access_token
        self.api_key = api_key
        self._session: Optional[aiohttp.ClientSession] = None

    async def _get_session(self) -> aiohttp.ClientSession:
        if not self._session or self._session.closed:
            headers = {
                "Authorization": f"Bearer {self.access_token}",
                "x-api-key": self.api_key,
                "accept": "application/json"
            }
            self._session = aiohttp.ClientSession(headers=headers, timeout=aiohttp.ClientTimeout(total=30))
        return self._session

    async def close(self):
        if self._session and not self._session.closed:
            await self._session.close()

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=5))
    async def get_market_quote(self, instrument_keys: List[str]) -> Dict[str, Any]:
        # Chunk in batches of 25 to respect URL size limits
        data = {}
        session = await self._get_session()
        for i in range(0, len(instrument_keys), 25):
            batch = instrument_keys[i:i+25]
            params = {"instrument_keys": ",".join(batch)}
            async with session.get(f"{BASE_URL}/market/quotes", params=params) as r:
                r.raise_for_status()
                j = await r.json()
                if isinstance(j, dict):
                    data.update(j.get("data", {}))
        return data

    async def get_option_chain(self, symbol: str, expiry: Optional[str] = None) -> Dict[str, Any]:
        # Some accounts have /derivatives/option-chain
        session = await self._get_session()
        params = {"symbol": symbol}
        if expiry:
            params["expiry_date"] = expiry
        async with session.get(f"{BASE_URL}/derivatives/option-chain", params=params) as r:
            r.raise_for_status()
            return await r.json()

    async def get_ohlc(self, instrument_key: str, interval: str = "5minute", to: Optional[str] = None, count: int = 50) -> Dict[str, Any]:
        session = await self._get_session()
        params = {"instrument_key": instrument_key, "interval": interval, "to_date": to, "count": str(count)}
        async with session.get(f"{BASE_URL}/historical-candle", params=params) as r:
            r.raise_for_status()
            return await r.json()

    async def search_instruments(self, query: str) -> Dict[str, Any]:
        session = await self._get_session()
        params = {"q": query}
        async with session.get(f"{BASE_URL}/instruments/search", params=params) as r:
            r.raise_for_status()
            return await r.json()


def map_chain_by_tradingsymbol(chain_json):
    """
    Try to map chain rows by 'tradingsymbol' or compose from fields.
    Expected chain structure varies; we try common shapes.
    Returns: dict[tradingsymbol] -> {iv, delta, gamma, theta, vega}
    """
    out = {}
    data = chain_json.get("data") if isinstance(chain_json, dict) else None
    rows = data or []
    for row in rows:
        # Common field names (be defensive)
        ts = row.get("tradingsymbol") or row.get("trading_symbol") or row.get("symbol")
        greeks = row.get("greeks") or {}
        iv = greeks.get("iv") or row.get("implied_volatility")
        delta = greeks.get("delta") or row.get("delta")
        gamma = greeks.get("gamma") or row.get("gamma")
        theta = greeks.get("theta") or row.get("theta")
        vega = greeks.get("vega") or row.get("vega")
        if ts:
            out[str(ts)] = {
                "iv": float(iv) if iv is not None else None,
                "delta": float(delta) if delta is not None else None,
                "gamma": float(gamma) if gamma is not None else None,
                "theta": float(theta) if theta is not None else None,
                "vega": float(vega) if vega is not None else None,
            }
    return out
