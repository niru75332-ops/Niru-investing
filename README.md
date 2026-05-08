# Nifty / Bank Nifty Alert Bot

Sends Telegram alerts when **Nifty 50** or **Bank Nifty** crashes past your threshold intraday, and a **daily report at 15:10 IST**.

## Defaults
- Crash threshold: **-1.5%** from previous close (configurable)
- Daily report: **15:10 IST**, Mon–Fri
- Crash alert: fires **once per index per day** (won't spam you)

---

## Step 1 — Create your Telegram bot (5 min)

1. Open Telegram, search for **`@BotFather`**, start chat.
2. Send `/newbot`. Pick a name (e.g. *Nirdesh Nifty Alerts*) and a username ending in `bot` (e.g. `nirdesh_nifty_bot`).
3. BotFather replies with a **token** like `1234567890:ABCdef...`. Save it.
4. Search for **`@userinfobot`** in Telegram, start chat. It replies with your **chat ID** (a number like `123456789`). Save it.
5. Open your new bot and click **Start** — bots can't message you until you message them first.

You now have:
- `TELEGRAM_BOT_TOKEN` = the token from BotFather
- `TELEGRAM_CHAT_ID` = your number from userinfobot

---

## Step 2 — Deploy on Render.com (free, always-on)

1. Push this folder to a new **GitHub repo** (any name). Three files: `main.py`, `requirements.txt`, `README.md`.
2. Go to **render.com** → sign up (free) → **New +** → **Background Worker**.
3. Connect your GitHub, pick the repo.
4. Settings:
   - **Environment:** Python 3
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `python main.py`
   - **Instance Type:** Free
5. Under **Environment Variables**, add:
   - `TELEGRAM_BOT_TOKEN` = (your token)
   - `TELEGRAM_CHAT_ID` = (your chat id)
   - `CRASH_THRESHOLD_PCT` = `-1.5` *(optional, change anytime)*
   - `TZ` = `Asia/Kolkata`
6. Click **Create Background Worker**. First deploy takes 2–3 min.

You should immediately get a Telegram message: *"✅ Nifty/BankNifty alert bot is live."*

---

## Step 3 — Test it

Lower `CRASH_THRESHOLD_PCT` to `-0.1` for a few minutes during market hours — you'll get a crash alert. Then change it back to `-1.5`. Render redeploys automatically when you change env vars.

---

## Local test (optional)

```bash
pip install -r requirements.txt
export TELEGRAM_BOT_TOKEN="..."
export TELEGRAM_CHAT_ID="..."
export CRASH_THRESHOLD_PCT="-1.5"
python main.py
```

---

## Tweaking later

- **Add more assets** — edit the `SYMBOLS` dict in `main.py`. Use Yahoo Finance tickers (e.g. `RELIANCE.NS`, `TCS.NS`, `^CNXIT` for Nifty IT).
- **Change report time** — edit `REPORT_TIME` in `main.py`.
- **Multiple thresholds** (e.g. alert at -1%, -2%, -3% separately) — easy to add, just ask.

---

## Notes

- Yahoo Finance data is delayed ~1 min for Indian indices. Fine for crash alerts, not for live trading.
- Render free tier: 750 hours/month, enough to run 24/7 on one worker.
- If Render sleeps the worker (shouldn't happen on Background Worker plan, only Web Services sleep), upgrade to a paid plan ($7/mo) or move to Railway/Fly.io.
