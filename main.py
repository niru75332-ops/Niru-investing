"""
Nifty / Bank Nifty intraday alert bot.

Runs on Render.com (or any always-on host).
- Polls Yahoo Finance every 60s during NSE market hours (09:15 - 15:30 IST).
- Sends an instant Telegram alert if either index drops past CRASH_THRESHOLD_PCT
  from the previous close (fires at most once per index per day).
- Sends a daily summary report at 15:10 IST.
"""

import os
import time
import logging
from datetime import datetime, time as dtime
from zoneinfo import ZoneInfo

import requests
import yfinance as yf

# ---------- Config ----------
TELEGRAM_BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
TELEGRAM_CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]

# % drop from previous close that triggers an instant crash alert
CRASH_THRESHOLD_PCT = float(os.environ.get("CRASH_THRESHOLD_PCT", "-1.5"))

# Yahoo Finance tickers
SYMBOLS = {
    "Nifty 50": "^NSEI",
    "Bank Nifty": "^NSEBANK",
}

IST = ZoneInfo("Asia/Kolkata")
MARKET_OPEN = dtime(9, 15)
MARKET_CLOSE = dtime(15, 30)
REPORT_TIME = dtime(15, 10)
POLL_SECONDS = 60

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
log = logging.getLogger("nifty-alerts")


# ---------- Telegram ----------
def send_telegram(text: str) -> None:
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    try:
        r = requests.post(
            url,
            json={
                "chat_id": TELEGRAM_CHAT_ID,
                "text": text,
                "parse_mode": "HTML",
                "disable_web_page_preview": True,
            },
            timeout=15,
        )
        r.raise_for_status()
    except Exception as e:
        log.error("Telegram send failed: %s", e)


# ---------- Market data ----------
def fetch_quote(ticker: str) -> dict | None:
    """Return dict with prev_close, open, high, low, current, pct_change."""
    try:
        t = yf.Ticker(ticker)
        # 2 days of 1-min bars gives us today's session + yesterday's close
        hist = t.history(period="2d", interval="1m", auto_adjust=False)
        if hist.empty:
            return None

        # Convert index to IST for slicing today's bars
        hist.index = hist.index.tz_convert(IST)
        today = datetime.now(IST).date()
        today_bars = hist[hist.index.date == today]
        if today_bars.empty:
            return None

        # Previous close: last close from before today
        prev_bars = hist[hist.index.date < today]
        prev_close = float(prev_bars["Close"].iloc[-1]) if not prev_bars.empty else None

        # Fallback to daily history if intraday didn't give us yesterday
        if prev_close is None:
            daily = t.history(period="5d", interval="1d", auto_adjust=False)
            if len(daily) >= 2:
                prev_close = float(daily["Close"].iloc[-2])

        if prev_close is None or prev_close == 0:
            return None

        current = float(today_bars["Close"].iloc[-1])
        return {
            "prev_close": prev_close,
            "open": float(today_bars["Open"].iloc[0]),
            "high": float(today_bars["High"].max()),
            "low": float(today_bars["Low"].min()),
            "current": current,
            "pct_change": (current - prev_close) / prev_close * 100,
        }
    except Exception as e:
        log.error("Failed to fetch %s: %s", ticker, e)
        return None


# ---------- Formatting ----------
def fmt_quote(name: str, q: dict) -> str:
    arrow = "🔻" if q["pct_change"] < 0 else "🟢"
    return (
        f"<b>{name}</b> {arrow}\n"
        f"  Current: {q['current']:,.2f} ({q['pct_change']:+.2f}%)\n"
        f"  Prev Close: {q['prev_close']:,.2f}\n"
        f"  Open: {q['open']:,.2f}  |  High: {q['high']:,.2f}  |  Low: {q['low']:,.2f}"
    )


def daily_report() -> str:
    lines = [f"📊 <b>Daily Report — {datetime.now(IST).strftime('%d %b %Y, %H:%M IST')}</b>", ""]
    for name, ticker in SYMBOLS.items():
        q = fetch_quote(ticker)
        lines.append(fmt_quote(name, q) if q else f"<b>{name}</b>: data unavailable")
        lines.append("")
    return "\n".join(lines).strip()


def crash_alert_msg(name: str, q: dict) -> str:
    return (
        f"🚨 <b>CRASH ALERT — {name}</b>\n\n"
        f"Down <b>{q['pct_change']:+.2f}%</b> from previous close.\n"
        f"Threshold was {CRASH_THRESHOLD_PCT:+.2f}%.\n\n"
        f"{fmt_quote(name, q)}"
    )


# ---------- Main loop ----------
def is_market_hours(now: datetime) -> bool:
    if now.weekday() >= 5:  # Sat/Sun
        return False
    return MARKET_OPEN <= now.time() <= MARKET_CLOSE


def main() -> None:
    log.info("Bot started. Crash threshold: %s%%", CRASH_THRESHOLD_PCT)
    send_telegram(
        f"✅ Nifty/BankNifty alert bot is live.\n"
        f"Crash threshold: {CRASH_THRESHOLD_PCT:+.2f}%\n"
        f"Daily report at {REPORT_TIME.strftime('%H:%M')} IST."
    )

    crash_fired_for: set[str] = set()      # tickers that already triggered today
    report_sent_for_date = None             # date object of last report sent
    last_reset_date = datetime.now(IST).date()

    while True:
        try:
            now = datetime.now(IST)

            # Daily reset at midnight IST
            if now.date() != last_reset_date:
                crash_fired_for.clear()
                last_reset_date = now.date()
                log.info("New day — alert state reset.")

            if is_market_hours(now):
                # Crash check
                for name, ticker in SYMBOLS.items():
                    if ticker in crash_fired_for:
                        continue
                    q = fetch_quote(ticker)
                    if q and q["pct_change"] <= CRASH_THRESHOLD_PCT:
                        log.warning("Crash alert for %s: %.2f%%", name, q["pct_change"])
                        send_telegram(crash_alert_msg(name, q))
                        crash_fired_for.add(ticker)

                # Daily report at 15:10 IST
                if (
                    now.time() >= REPORT_TIME
                    and report_sent_for_date != now.date()
                ):
                    log.info("Sending daily report.")
                    send_telegram(daily_report())
                    report_sent_for_date = now.date()

            time.sleep(POLL_SECONDS)
        except KeyboardInterrupt:
            log.info("Shutting down.")
            break
        except Exception as e:
            log.exception("Loop error: %s", e)
            time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    main()
