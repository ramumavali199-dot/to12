from typing import Dict, Any, List
import asyncio
from telegram import Bot
from telegram.constants import ParseMode

def format_alert(payload: Dict[str, Any]) -> str:
    # User's desired format + compact extras
    lines = [
        f"*{payload.get('name','Instrument')}*",
        f"{payload.get('side','CE/PE')} *{payload.get('action','BUY')}*",
        f"Entry: `{payload.get('entry')}`",
        f"Target(s): `{', '.join(map(str,payload.get('targets',[])))}`",
        f"SL: `{payload.get('stop_loss')}`",
        f"Why: {payload.get('reason','')}".strip(),
        f"Signal: `{payload.get('signal_type','')}`",
        f"VWAP: `{payload.get('vwap','')}`",
        f"ORB(H/L): `{payload.get('orb_high','')}` / `{payload.get('orb_low','')}`",
        f"Time: `{payload.get('time','')}`",
    ]
    return "\n".join(lines)

async def send_alert(bot_token: str, chat_ids: List[str], text: str) -> None:
    bot = Bot(token=bot_token)
    tasks = [bot.send_message(chat_id=cid, text=text, parse_mode=ParseMode.MARKDOWN) for cid in chat_ids]
    await asyncio.gather(*tasks)
