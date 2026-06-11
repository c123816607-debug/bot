import os
import ccxt
import requests
from datetime import datetime

# =====================
# OKX
# =====================

API_KEY = os.getenv("OKX_API_KEY")
SECRET = os.getenv("OKX_SECRET")
PASSPHRASE = os.getenv("OKX_PASSPHRASE")
# =====================
# TELEGRAM
# =====================

USE_TELEGRAM = True

TELEGRAM_BOT_TOKEN = os.getenv("TG_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TG_CHAT_ID")
# =====================
# SIGNAL BOTS
# =====================
AUTO_FETCH_BOTS = True


def safe_float(x, default=0):
    try:
        return float(x or default)
    except:
        return default


def send_telegram(message):

    if not USE_TELEGRAM:
        return

    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"

    requests.post(
        url,
        data={
            "chat_id": TELEGRAM_CHAT_ID,
            "text": message
        },
        timeout=30
    )
def fetch_signal_bots(okx):
    result = okx.private_get_tradingbot_signal_orders_algo_pending({
        "algoOrdType": "contract"
    })

    data = result.get("data", [])

    bots = []

    for item in data:
        bots.append({
            "name": item.get("signalChanName", "Unnamed Signal Bot"),
            "algoId": item.get("algoId", "")
        })

    bots.sort(key=lambda x: x["name"])

    return bots

def get_bot_report(okx, bot):

    result = okx.private_get_tradingbot_signal_positions({
        "algoOrdType": "contract",
        "algoId": bot["algoId"]
    })

    positions = result.get("data", [])

    long_usd = 0
    short_usd = 0

    rows = []

    for p in positions:

        pos = safe_float(p.get("pos"))
        notional = abs(safe_float(p.get("notionalUsd")))
        inst_id = p.get("instId", "")

        if notional == 0:
            continue

        if pos > 0:
            side = "LONG"
            long_usd += notional
        else:
            side = "SHORT"
            short_usd += notional

        symbol = inst_id.replace("-USDT-SWAP", "")

        rows.append({
            "symbol": symbol,
            "side": side,
            "notional": notional
        })

    gross = long_usd + short_usd
    net = long_usd - short_usd

    neutral_ratio = abs(net) / gross if gross > 0 else 0

    status = "✅"

    if neutral_ratio > 0.05:
        status = "🚨"
    elif neutral_ratio > 0.02:
        status = "⚠️"

    lines = []

    lines.append(f"{status} {bot['name']}")
    lines.append("")
    lines.append(f"Long : {long_usd:,.0f}")
    lines.append(f"Short: {short_usd:,.0f}")
    lines.append(f"Net  : {net:,.0f}")
    lines.append(f"Ratio: {neutral_ratio:.2%}")
    lines.append("")
    lines.append("Positions:")

    rows.sort(
        key=lambda x: x["notional"],
        reverse=True
    )

    for r in rows:
        lines.append(
            f"{r['symbol']} {r['side']} {r['notional']:,.2f} USDT"
        )

    return "\n".join(lines)


def main():

    okx = ccxt.okx({
        "apiKey": API_KEY,
        "secret": SECRET,
        "password": PASSPHRASE,
        "enableRateLimit": True,
    })

    reports = []

    reports.append(
        f"📊 Signal Bot Daily Audit\n{datetime.now():%Y-%m-%d %H:%M}"
    )

    bots = fetch_signal_bots(okx)

    reports.append(f"策略數量: {len(bots)}")

    for bot in bots:

        reports.append(
            "\n====================\n"
        )

        reports.append(
            get_bot_report(okx, bot)
        )

    final_message = "\n".join(reports)

    print(final_message)

    send_telegram(final_message)


if __name__ == "__main__":
    main()