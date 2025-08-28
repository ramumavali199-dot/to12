import asyncio, os
from dotenv import load_dotenv
from .config import settings
from .upstox import UpstoxClient
from .scanning import scan_once
from .gpt import build_prompt, call_gpt_async
from .telegram_alerts import send_alert, format_alert
from .utils import is_market_hours, now_ist

load_dotenv()

async def process_loop():
    client = UpstoxClient(settings.upstox_access_token, settings.upstox_api_key)
    while True:
        try:
            if is_market_hours(settings.timezone):
                try:
                    candidates = await scan_once(client, os.path.join(os.path.dirname(__file__), "instruments", "instruments.csv"))
                except Exception as e:
                    # protect against crashes; log and continue
                    print(f"[scan_error] {e}")
                    candidates = []
                alerts = []

                for c in candidates:
                    payload = {
                        "tradingsymbol": c["tradingsymbol"],
                        "ltp": c["ltp"],
                        "price_action_reason": c["price_action_reason"],
                        "oi_change_pct": c["oi_change_pct"],
                        "volume_surge": c["volume_surge"],
                        "iv": c.get("greeks",{}).get("iv"),
                        "atr": None,
                    }

                    if (not settings.alert_only) and settings.openai_api_key:
                        try:
                            prompt = build_prompt(payload)
                            g = await call_gpt_async(settings.openai_api_key, settings.openai_model, prompt)
                            if g.get("confidence", 0) and float(g["confidence"]) >= settings.min_confidence:
                                text = format_alert({
                                    "name": c["tradingsymbol"],
                                    "side": g.get("side",""),
                                    "action": "BUY" if g.get("side") in ("CE","PE") else "",
                                    "entry": g.get("entry",""),
                                    "targets": g.get("targets",[]),
                                    "stop_loss": g.get("stop_loss",""),
                                    "reason": c["price_action_reason"],
                                    "signal_type": c.get("signal_type",""),
                                    "vwap": c.get("vwap",""),
                                    "orb_high": c.get("orb_high",""),
                                    "orb_low": c.get("orb_low",""),
                                    "confidence": g.get("confidence",""),
                                    "time": now_ist(settings.timezone).strftime("%Y-%m-%d %H:%M:%S")
                                })
                                alerts.append(text)
                        except Exception as e:
                            print(f"[gpt_error] {e}")
                    else:
                        # Alert-only path (default): send direct
                        text = format_alert({
                            "name": c["tradingsymbol"],
                            "side": c["side_hint"],
                            "action": "BUY",
                            "entry": c["ltp"],
                            "targets": [],
                            "stop_loss": "",
                            "reason": c["price_action_reason"],
                            "signal_type": c.get("signal_type",""),
                            "vwap": c.get("vwap",""),
                            "orb_high": c.get("orb_high",""),
                            "orb_low": c.get("orb_low",""),
                            "confidence": "",
                            "time": now_ist(settings.timezone).strftime("%Y-%m-%d %H:%M:%S")
                        })
                        alerts.append(text)

                if alerts:
                    await send_alert(settings.telegram_bot_token, settings.telegram_chat_ids, "\n\n".join(alerts))

            else:
                # Idle when market is closed (Mon–Fri hours only)
                print("[idle] Market closed — sleeping...")
            await asyncio.sleep(max(60, settings.scan_interval_minutes * 60))
        except Exception as e:
            print(f"[scan_error] {e}")
            import traceback; traceback.print_exc()
            # brief backoff on error
            await asyncio.sleep(5)
    # never reached; client kept open while scanner runs


def main():
    asyncio.run(process_loop())

if __name__ == "__main__":
    main()
