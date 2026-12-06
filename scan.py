import json
import os
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

import requests
import yfinance as yf

TOKEN = os.environ["TELEGRAM_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]

MIN_CHANGE = float(os.environ.get("MIN_CHANGE", "10"))
MIN_PRICE = float(os.environ.get("MIN_PRICE", "0.5"))
MIN_VOLUME = int(os.environ.get("MIN_VOLUME", "100000"))
STEP = float(os.environ.get("STEP", "10"))

SEEN_FILE = "seen.json"
NASDAQ_CODES = {"NMS", "NGM", "NCM"}


def send(text):
    r = requests.post(
        f"https://api.telegram.org/bot{TOKEN}/sendMessage",
        data={"chat_id": CHAT_ID, "text": text, "disable_web_page_preview": True},
        timeout=20,
    )
    r.raise_for_status()


def load_seen(today):
    try:
        with open(SEEN_FILE) as f:
            data = json.load(f)
        if data.get("date") == today:
            return data
    except Exception:
        pass
    return {"date": today, "alerted": {}}


def save_seen(data):
    with open(SEEN_FILE, "w") as f:
        json.dump(data, f)


def main():
    now = datetime.now(ZoneInfo("America/New_York"))

    if os.environ.get("TEST") == "1":
        send("✅ Bot çalışıyor. Bildirimler bu şekilde gelecek.")
        save_seen(load_seen(now.strftime("%Y-%m-%d")))
        return

    minutes = now.hour * 60 + now.minute
    if now.weekday() >= 5 or minutes < 4 * 60 or minutes > 20 * 60:
        save_seen(load_seen(now.strftime("%Y-%m-%d")))
        return

    today = now.strftime("%Y-%m-%d")
    seen = load_seen(today)

    result = yf.screen("day_gainers", count=100)
    quotes = result.get("quotes", [])

    for q in quotes:
        symbol = q.get("symbol")
        exch = q.get("exchange")
        price = q.get("regularMarketPrice") or 0
        chg = q.get("regularMarketChangePercent") or 0
        vol = q.get("regularMarketVolume") or 0

        if exch not in NASDAQ_CODES:
            continue
        if chg < MIN_CHANGE or price < MIN_PRICE or vol < MIN_VOLUME:
            continue

        last = seen["alerted"].get(symbol)
        if last is not None and chg < last + STEP:
            continue

        name = q.get("shortName") or ""
        send(
            f"🚀 {symbol} {name}\n"
            f"Değişim: %{chg:.1f}\n"
            f"Fiyat: ${price:.2f}\n"
            f"Hacim: {vol:,}"
        )
        seen["alerted"][symbol] = chg

    save_seen(seen)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print("Hata:", e, file=sys.stderr)
        raise
