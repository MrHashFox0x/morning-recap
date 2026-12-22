"""Economic calendar: what is coming in the next 24 hours and later this week."""
import json
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from recap.http import fetch
from recap.runner import run_all

FOREX_FACTORY = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"
PARIS = ZoneInfo("Europe/Paris")
CURRENCIES = {"USD", "EUR", "GBP", "JPY", "CNY"}


def parse_calendar(text: str, now: datetime) -> dict:
    now = now.astimezone(PARIS)
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    # A rolling 24 hours, not "today": Asian events of the coming night matter too.
    limit = now + timedelta(hours=24)
    agenda = {"next_24h": [], "later_this_week": [], "holidays_next_24h": []}
    for event in json.loads(text):
        if event["country"] not in CURRENCIES:
            continue
        when = datetime.fromisoformat(event["date"]).astimezone(PARIS)
        item = {"paris_time": when.strftime("%Y-%m-%d %H:%M"), "currency": event["country"]}
        item["title"] = event["title"]
        if event["impact"] == "Holiday":
            if midnight <= when < limit:
                agenda["holidays_next_24h"].append(item)
            continue
        item |= {k: event[k] for k in ("impact", "forecast", "previous")}
        if now <= when < limit and event["impact"] in {"High", "Medium"}:
            agenda["next_24h"].append(item)
        elif when >= limit and event["impact"] == "High":
            agenda["later_this_week"].append(item)
    return agenda


def week() -> dict:
    return parse_calendar(fetch(FOREX_FACTORY), datetime.now(PARIS))


SOURCES = {"calendar": week}


def collect() -> dict:
    return run_all(SOURCES)


if __name__ == "__main__":
    print(json.dumps(collect(), indent=2))
