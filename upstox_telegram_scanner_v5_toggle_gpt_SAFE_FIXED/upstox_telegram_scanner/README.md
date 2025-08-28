# Upstox × Telegram Options Scanner (with optional GPT trade structuring)

This repo gives you a production-ready scaffold to:
- Scan NIFTY50 / SENSEX / MIDSELECT / NIFTY TOP 50 option contracts **every 5 minutes**.
- Use simple price-action + OI/Volume filters to shortlist trades.
- (Optional) Ask GPT to propose Entry / Targets / SL and **only** send to Telegram if confidence ≥ threshold (default 0.55).

> Billing control: GPT is **only** called for shortlisted setups; thresholds keep noise low.

## 1) Config
Copy `.env.example` to `.env` and fill:
- `UPSTOX_ACCESS_TOKEN`, `UPSTOX_API_KEY`
- `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`
- Optional: `OPENAI_API_KEY` (set if you want GPT suggestions), `OPENAI_MODEL`.

## 2) Instruments
Put your master CSV at `upstox_telegram_scanner/instruments/instruments.csv` with columns:
```
underlying,tradingsymbol,expiry,strike,option_type,instrument_key,lot_size
```
The scanner auto-picks the **nearest unexpired** expiry. If a given expiry is missing, it will automatically use the next available one.

> You already provided a PDF of instrument keys. Convert to CSV and paste here. (We left example rows.)

## 3) Run locally
```
pip install -r requirements.txt
python -m upstox_telegram_scanner.main
```

## 4) Deploy to Railway
- Create a new project from your GitHub repo.
- Add environment variables from `.env` in the Railway dashboard.
- The provided `Procfile` runs a **worker**: `python -m upstox_telegram_scanner.main`.

## 5) How it works
- `upstox.py`: light async client (quotes, option-chain, candles).
- `scanning.py`: reads `instruments.csv` → picks current expiry → gets quotes & 5m candles → signals:
  - **Breakout/Breakdown** vs last 3 candles
  - **Volume/OI filter** (surge & % change)
- `gpt.py`: builds a compact prompt and parses JSON.
- `telegram_alerts.py`: formats + sends Markdown alert.

## 6) Alert format
```
<Instrument>
CE/PE BUY
Entry: <price>
Target(s): <t1, t2, ...>
SL: <price>
Why: <short reason>
Confidence: <0-1>
Time: <IST timestamp>
```

## 7) Notes
- Market hours guard (09:15–15:30 IST).
- State is cached in `state.json` to compute OI% and volume surge.
- Replace `BASE_URL` or paths if your Upstox API plan exposes v3 endpoints.

---

Made for Railway deploys and low GPT usage.
