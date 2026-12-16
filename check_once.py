#!/usr/bin/env python3
"""
Gold (XAU/USD) round-50 SMS alert via Kavenegar - ONE-SHOT version for GitHub Actions.
Runs once per call (GitHub runs it every 5 minutes). State is kept in state.json.
Keys come from GitHub Secrets (environment variables).
"""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

KAVENEGAR_API_KEY = os.environ["KAVENEGAR_API_KEY"]
RECEIVER = os.environ["RECEIVER"]
TWELVEDATA_KEY = os.environ["TWELVEDATA_KEY"]
SENDER = os.getenv("KAVENEGAR_SENDER", "")

STEP = 50
NEAR = 3.0
COOLDOWN = 30 * 60
ACTIVE_WINDOWS = [(3, 5), (9, 21)]  # Iran time
UP_ARROW = "🟢⬆"
DOWN_ARROW = "🔴⬇"

IRAN_TZ = timezone(timedelta(hours=3, minutes=30))
STATE_FILE = "state.json"


def load_state():
    try:
        with open(STATE_FILE) as f:
            return json.load(f)
    except Exception:
        return {}


def save_state(state, old):
    if state != old:
        with open(STATE_FILE, "w") as f:
            json.dump(state, f)


def get_price():
    url = "https://api.twelvedata.com/price?" + urllib.parse.urlencode(
        {"symbol": "XAU/USD", "apikey": TWELVEDATA_KEY}
    )
    with urllib.request.urlopen(url, timeout=20) as r:
        return float(json.loads(r.read())["price"])


def send_sms(text):
    url = f"https://api.kavenegar.com/v1/{KAVENEGAR_API_KEY}/sms/send.json"
    params = {"receptor": RECEIVER, "message": text}
    if SENDER:
        params["sender"] = SENDER
    data = urllib.parse.urlencode(params).encode()
    try:
        with urllib.request.urlopen(url, data=data, timeout=20) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        print("KAVENEGAR ERROR:", e.code, e.read().decode("utf-8", "replace"))
        print("SENDER USED:", repr(SENDER))
        sys.exit(1)


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "test":
        print("Test mode")
        print("Price:", get_price())
        print(send_sms("تست هشدار طلا - اگر این پیام رو می‌بینی همه چیز درسته"))
        return

    h = datetime.now(IRAN_TZ).hour
    if not any(a <= h < b for a, b in ACTIVE_WINDOWS):
        print("Outside active window, skipping.")
        return

    old = load_state()
    state = dict(old)
    price = get_price()
    level = round(price / STEP) * STEP
    dist = abs(price - level)
    print(f"price={price} level={level} dist={dist:.2f}")

    if dist > NEAR:
        state["level"] = level
        state["side"] = "above" if price > level else "below"
    else:
        if time.time() - state.get("last_sms", 0) >= COOLDOWN:
            if state.get("level") == level:
                came_from_above = state.get("side") == "above"
            else:
                came_from_above = price > level
            arrow = DOWN_ARROW if came_from_above else UP_ARROW
            print(send_sms(f"{arrow} طلا\nقیمت {price:.2f}\nخط رند {level}\nفاصله {dist:.2f}$"))
            state["last_sms"] = int(time.time())
        else:
            print("In cooldown, no SMS.")
    save_state(state, old)


if __name__ == "__main__":
    main()
