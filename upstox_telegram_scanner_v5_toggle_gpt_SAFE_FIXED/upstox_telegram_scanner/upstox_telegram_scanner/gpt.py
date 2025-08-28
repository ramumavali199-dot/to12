from typing import Dict, Any
import os

def build_prompt(context: Dict[str, Any]) -> str:
    # Keep it short to reduce tokens
    tpl = f"""
You are an options scalper risk manager. Propose a single trade idea for the instrument below.
Return JSON with keys: side (CE/PE), entry, stop_loss, targets (array), confidence (0-1), rationale.

Instrument: {context.get('tradingsymbol')}
LTP: {context.get('ltp')}
Breakout: {context.get('price_action_reason')}
OI Change %: {context.get('oi_change_pct')}
Volume Surge x: {context.get('volume_surge')}
IV: {context.get('iv')}
ATR(underlying): {context.get('atr')}
Risk note: prefer 1:2 R:R; SL tight near structure.
Only JSON. No extra text.
    """.strip()
    return tpl

async def call_gpt_async(api_key: str, model: str, prompt: str) -> Dict[str, Any]:
    # Lazy import to avoid dependency if not used
    from openai import AsyncOpenAI
    client = AsyncOpenAI(api_key=api_key)
    resp = await client.chat.completions.create(
        model=model,
        messages=[{"role":"user","content":prompt}],
        temperature=0.2,
        max_tokens=180,
    )
    content = resp.choices[0].message.content if resp.choices else "{}"
    import json
    try:
        return json.loads(content)
    except Exception:
        return {"error":"bad_json","raw":content}
