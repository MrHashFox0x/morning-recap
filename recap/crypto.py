"""Crypto: prices, movers, funding, liquidity, sentiment and newly listed projects."""
import json
import time
from datetime import datetime, timezone

from recap.http import fetch
from recap.markets import percent
from recap.runner import run_all

COINGECKO = "https://api.coingecko.com/api/v3/coins/markets?vs_currency=usd&order=market_cap_desc"
COINGECKO_GLOBAL = "https://api.coingecko.com/api/v3/global"
HYPERLIQUID = "https://api.hyperliquid.xyz/info"
LLAMA_TVL = "https://api.llama.fi/v2/historicalChainTvl"
LLAMA_STABLECOINS = "https://stablecoins.llama.fi/stablecoincharts/all"
LLAMA_DEX = (
    "https://api.llama.fi/overview/dexs"
    "?excludeTotalDataChart=true&excludeTotalDataChartBreakdown=true"
)
LLAMA_PROTOCOLS = "https://api.llama.fi/protocols"
FEAR_GREED = "https://api.alternative.me/fng/?limit=2"

MAJORS = ("bitcoin", "ethereum", "solana")
MIN_MOVER_VOLUME = 10_000_000
MIN_OPEN_INTEREST = 10_000_000
MIN_PROJECT_TVL = 1_000_000
DAY = 86_400


def coin(raw: dict) -> dict:
    return {
        "name": raw["name"],
        "symbol": raw["symbol"].upper(),
        "price_usd": raw["current_price"],
        "change_24h_pct": round(raw["price_change_percentage_24h"], 2),
        "change_7d_pct": round(raw.get("price_change_percentage_7d_in_currency") or 0, 2),
        "volume_24h_usd": raw["total_volume"],
    }


def summarize_prices(coins: list[dict], meme_ids: set[str]) -> dict:
    coins = [c for c in coins if c.get("price_change_percentage_24h") is not None]
    cap = sum(c["market_cap"] or 0 for c in coins)
    cap_change = sum(c.get("market_cap_change_24h") or 0 for c in coins)
    movers = sorted(
        (
            c for c in coins
            if c["id"] not in meme_ids and (c["total_volume"] or 0) >= MIN_MOVER_VOLUME
        ),
        key=lambda c: c["price_change_percentage_24h"],
    )
    by_id = {c["id"]: c for c in coins}
    return {
        "majors": [coin(by_id[name]) for name in MAJORS],
        # CoinGecko's own global change contradicted BTC and ETH, so we compute it ourselves.
        "top200_market_cap_usd": cap,
        "top200_market_cap_change_24h_pct": percent(cap, cap - cap_change),
        "gainers": [coin(c) for c in movers[::-1][:5] if c["price_change_percentage_24h"] > 0],
        "losers": [coin(c) for c in movers[:5] if c["price_change_percentage_24h"] < 0],
    }


def prices() -> dict:
    coins = json.loads(fetch(f"{COINGECKO}&per_page=200&price_change_percentage=7d"))
    memes = json.loads(fetch(f"{COINGECKO}&per_page=250&category=meme-token"))
    return summarize_prices(coins, {c["id"] for c in memes})


def dominance() -> dict:
    share = json.loads(fetch(COINGECKO_GLOBAL))["data"]["market_cap_percentage"]
    return {"btc_pct": round(share["btc"], 1), "eth_pct": round(share["eth"], 1)}


def summarize_funding(universe: list[dict], contexts: list[dict]) -> dict:
    perps = []
    for asset, context in zip(universe, contexts):
        if asset.get("isDelisted"):
            continue
        perps.append({
            "symbol": asset["name"],
            # Hyperliquid pays funding every hour, hence 24 * 365 payments a year.
            "funding_annualized_pct": round(float(context["funding"]) * 24 * 365 * 100, 1),
            "open_interest_usd": round(float(context["openInterest"]) * float(context["markPx"])),
        })
    liquid = [p for p in perps if p["open_interest_usd"] >= MIN_OPEN_INTEREST]
    liquid.sort(key=lambda p: p["funding_annualized_pct"])
    return {
        "majors": [p for p in perps if p["symbol"] in {"BTC", "ETH", "SOL"}],
        "most_negative": liquid[:3],
        "most_positive": liquid[::-1][:3],
        "neutral_level_pct": 11.0,  # Built-in interest rate: 0.00125% an hour.
    }


def funding() -> dict:
    meta, contexts = json.loads(fetch(HYPERLIQUID, body={"type": "metaAndAssetCtxs"}))
    return summarize_funding(meta["universe"], contexts)


def trend(series: list[tuple[int, float]]) -> dict:
    """Latest daily value with its 1 day and 7 day changes."""
    values = dict(series)
    last = max(values)
    result = {"value_usd": round(values[last])}
    for label, days in (("change_1d_pct", 1), ("change_7d_pct", 7)):
        old = values.get(last - days * DAY)
        result[label] = percent(values[last], old) if old else None
    result["as_of"] = datetime.fromtimestamp(last, timezone.utc).date().isoformat()
    return result


def tvl() -> dict:
    # In dollars, so it also moves with token prices, not only with deposits.
    return trend([(int(p["date"]), p["tvl"]) for p in json.loads(fetch(LLAMA_TVL))])


def stablecoins() -> dict:
    points = json.loads(fetch(LLAMA_STABLECOINS))
    return trend([(int(p["date"]), p["totalCirculatingUSD"]["peggedUSD"]) for p in points])


def dex_volume() -> dict:
    data = json.loads(fetch(LLAMA_DEX))
    return {
        "volume_24h_usd": round(data["total24h"]),
        "change_1d_pct": data["change_1d"],
        "week_over_week_pct": data["change_7dover7d"],
    }


def fear_greed() -> dict:
    today, yesterday = json.loads(fetch(FEAR_GREED))["data"]
    return {
        "value": int(today["value"]),
        "label": today["value_classification"],
        "yesterday": int(yesterday["value"]),
    }


def filter_projects(protocols: list[dict], now: float) -> list[dict]:
    recent = [
        p for p in protocols
        if (p.get("listedAt") or 0) >= now - 7 * DAY
        and (p.get("tvl") or 0) >= MIN_PROJECT_TVL
        and p.get("category") != "CEX"
    ]
    recent.sort(key=lambda p: p["tvl"], reverse=True)
    return [
        {
            "name": p["name"],
            "category": p.get("category"),
            "chains": p.get("chains", []),
            "tvl_usd": round(p["tvl"]),
            # Listed on DefiLlama that day. The project itself can be older.
            "days_since_listing": int((now - p["listedAt"]) // DAY),
            "description": p.get("description"),
            "url": p.get("url"),
        }
        for p in recent[:10]
    ]


def new_projects() -> list[dict]:
    return filter_projects(json.loads(fetch(LLAMA_PROTOCOLS, timeout=30)), time.time())


SOURCES = {
    "prices": prices,
    "dominance": dominance,
    "funding": funding,
    "tvl": tvl,
    "stablecoins": stablecoins,
    "dex_volume": dex_volume,
    "fear_greed": fear_greed,
    "new_projects": new_projects,
}


def collect() -> dict:
    return run_all(SOURCES)


if __name__ == "__main__":
    print(json.dumps(collect(), indent=2))
