"""Collect every source and write out/numbers.json and out/news.json."""
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

from recap import calendar, crypto, markets, news, rates

OUT = Path(__file__).resolve().parent.parent / "out"
NUMBERS = {"rates": rates, "markets": markets, "calendar": calendar, "crypto": crypto}


def failures(numbers: dict, headlines: dict) -> list[str]:
    failed = [
        f"{block}.{name}: {result['error']}"
        for block, results in numbers.items()
        for name, result in results.items()
        if not result["ok"]
    ]
    failed += [f"news.{name}: {error}" for name, error in headlines["failed_sources"].items()]
    failed += [
        f"news.{name}: {result['error']}"
        for name, result in headlines.items()
        if isinstance(result, dict) and result.get("ok") is False
    ]
    return failed


def main() -> int:
    with ThreadPoolExecutor() as pool:
        jobs = {name: pool.submit(module.collect) for name, module in NUMBERS.items()}
        headlines = pool.submit(news.collect).result()
        numbers = {name: job.result() for name, job in jobs.items()}
    failed = failures(numbers, headlines)
    stamp = datetime.now(calendar.PARIS).isoformat(timespec="minutes")
    OUT.mkdir(exist_ok=True)
    for name, data in {"numbers": numbers, "news": headlines}.items():
        document = {"collected_at": stamp, "failed": failed, **data}
        (OUT / f"{name}.json").write_text(json.dumps(document, indent=1, ensure_ascii=False))
    print(f"collected at {stamp}, {len(failed)} failed source(s)")
    print("\n".join(failed))
    # Without any market price there is nothing to explain, so stop there.
    return 0 if any(r["ok"] for r in numbers["markets"].values()) else 1


if __name__ == "__main__":
    sys.exit(main())
