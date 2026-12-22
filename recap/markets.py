"""Stocks, volatility, currencies and commodities, from Yahoo Finance (unofficial API)."""
import json
import time
import urllib.error
from datetime import date, datetime, timezone
from functools import partial
from urllib.parse import quote

from recap.http import fetch
from recap.runner import run_all

YAHOO = "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?range=10d&interval=1d"
SYMBOLS = {
    "sp500": "^GSPC",
    "nasdaq": "^IXIC",
    "stoxx600": "^STOXX",
    "cac40": "^FCHI",
    "dax": "^GDAXI",
    "nikkei": "^N225",
    "hang_seng": "^HSI",
    "shanghai": "000001.SS",
    "vix": "^VIX",
    "dollar_index": "DX-Y.NYB",
    "eur_usd": "EURUSD=X",
    "usd_jpy": "JPY=X",
}


# Yahoo's generic futures (BZ=F, HG=F...) glue successive contracts together, so on a roll day
# they show a price change that nobody earned. We follow one real contract instead.
MONTH_CODES = "FGHJKMNQUVXZ"  # January to December
FUTURES = {  # root, exchange, delivery months to consider
    "sp500_future": ("ES", "CME", "HMUZ"),
    "gold": ("GC", "CMX", "GJMQZ"),
    "copper": ("HG", "CMX", "HKNUZ"),
    "brent": ("BZ", "NYM", MONTH_CODES),
    "wti": ("CL", "NYM", MONTH_CODES),
}


def percent(new: float, old: float) -> float:
    return round((new / old - 1) * 100, 2) + 0.0


def parse_quote(text: str, now: float) -> dict:
    result = json.loads(text)["chart"]["result"][0]
    meta = result["meta"]
    offset = meta["gmtoffset"]

    def local_day(timestamp: float) -> str:
        return datetime.fromtimestamp(timestamp + offset, timezone.utc).date().isoformat()

    price, quoted_at = meta["regularMarketPrice"], meta["regularMarketTime"]
    day = local_day(quoted_at)
    # Compare with earlier days only: Yahoo can leave today's bar empty (seen on Asian indices).
    closes = [
        close
        for timestamp, close in zip(result["timestamp"], result["indicators"]["quote"][0]["close"])
        if close is not None and local_day(timestamp) < day
    ]
    before_last, last = closes[-2:]
    session = meta["currentTradingPeriod"]["regular"]
    return {
        "price": round(price, 4),
        "change_pct": percent(price, last),
        "previous_session_change_pct": percent(last, before_last),
        "live": session["start"] <= quoted_at and now < session["end"],
        "quoted_at": datetime.fromtimestamp(quoted_at, timezone.utc).isoformat(),
    }


def market(symbol: str) -> dict:
    return parse_quote(fetch(YAHOO.format(symbol=quote(symbol))), time.time())


def next_contracts(root: str, exchange: str, months: str, today: date, count: int = 4) -> list[str]:
    contracts = []
    for index in range(today.month - 1, today.month + 23):
        code = MONTH_CODES[index % 12]
        if code in months:
            contracts.append(f"{root}{code}{(today.year + index // 12) % 100:02d}.{exchange}")
    return contracts[:count]


def volume(text: str) -> int:
    quotes = json.loads(text)["chart"]["result"][0]["indicators"]["quote"][0]
    return sum(v or 0 for v in quotes.get("volume", []))


def future(root: str, exchange: str, months: str) -> dict:
    charts = {}
    for contract in next_contracts(root, exchange, months, date.today()):
        try:
            charts[contract] = fetch(YAHOO.format(symbol=contract))
        except urllib.error.HTTPError as error:
            if error.code != 404:  # 404 means expired. Anything else could hide the main contract.
                raise
            error.close()
    if not charts:
        raise LookupError(f"no live contract found for {root}")
    main = max(charts, key=lambda contract: volume(charts[contract]))
    return {"contract": main, **parse_quote(charts[main], time.time())}


SOURCES = {name: partial(market, symbol) for name, symbol in SYMBOLS.items()}
SOURCES |= {name: partial(future, *spec) for name, spec in FUTURES.items()}


def collect() -> dict:
    return run_all(SOURCES, workers=3)  # Yahoo rate limits bursts.


if __name__ == "__main__":
    print(json.dumps(collect(), indent=2))
