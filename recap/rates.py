"""Interest rates: US Treasury curve, Fed funds, German Bunds and ECB rate, from official sources."""
import csv
import io
import json
from datetime import date, datetime

from recap.http import fetch
from recap.runner import run_all

TREASURY = (
    "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/"
    "daily-treasury-rates.csv/{year}/all?type={kind}"
    "&field_tdr_date_value={year}&page&_format=csv"
)
NY_FED = "https://markets.newyorkfed.org/api/rates/all/latest.json"
BUNDESBANK = (
    "https://api.statistiken.bundesbank.de/rest/data/BBSIS/"
    "D.I.ZST.ZI.EUR.S1311.B.A604.R{tenor}XX.R.A.A._Z._Z.A?lastNObservations=10&detail=dataonly"
)
BUNDESBANK_CSV = "application/vnd.sdmx.data+csv"
ECB_DEPOSIT = (
    "https://data-api.ecb.europa.eu/service/data/FM/D.U2.EUR.4F.KR.DFR.LEV"
    "?lastNObservations=2&format=csvdata"
)


def point(latest: float, previous: float, as_of: str) -> dict:
    return {
        "value_pct": round(latest, 3),
        "change_bp": round((latest - previous) * 100, 1) + 0.0,  # + 0.0 turns -0.0 into 0.0
        "as_of": as_of,
    }


def parse_treasury(text: str) -> list[dict]:
    rows = [r for r in csv.DictReader(io.StringIO(text)) if r.get("Date")]
    return sorted(rows, key=lambda r: datetime.strptime(r["Date"], "%m/%d/%Y"), reverse=True)


def treasury(kind: str, columns: dict[str, str]) -> dict:
    year = date.today().year
    rows = parse_treasury(fetch(TREASURY.format(year=year, kind=kind)))
    if len(rows) < 2:  # Early January: the previous close is in last year's file.
        rows += parse_treasury(fetch(TREASURY.format(year=year - 1, kind=kind)))
    latest, previous = rows[0], rows[1]
    as_of = datetime.strptime(latest["Date"], "%m/%d/%Y").date().isoformat()
    return {
        name: point(float(latest[col]), float(previous[col]), as_of)
        for name, col in columns.items()
    }


def us_nominal() -> dict:
    curve = treasury("daily_treasury_yield_curve", {"2y": "2 Yr", "10y": "10 Yr", "30y": "30 Yr"})
    ten, two = curve["10y"], curve["2y"]
    curve["slope_2s10s"] = {
        "value_bp": round((ten["value_pct"] - two["value_pct"]) * 100, 1),
        "change_bp": round(ten["change_bp"] - two["change_bp"], 1),
        "as_of": ten["as_of"],
    }
    return curve


def us_real() -> dict:
    return treasury("daily_treasury_real_yield_curve", {"10y": "10 YR"})


def fed_funds() -> dict:
    rates = json.loads(fetch(NY_FED))["refRates"]
    effr = next(r for r in rates if r["type"] == "EFFR")
    return {
        "effective_pct": effr["percentRate"],
        "target_range_pct": [effr["targetRateFrom"], effr["targetRateTo"]],
        "as_of": effr["effectiveDate"],
    }


def last_two(text: str, delimiter: str) -> dict:
    """Build a point from the two latest observations of a central bank CSV."""
    rows = csv.DictReader(io.StringIO(text), delimiter=delimiter)
    # The Bundesbank writes "." on days without a quote, such as weekends.
    quoted = [(r["TIME_PERIOD"], float(r["OBS_VALUE"])) for r in rows if r["OBS_VALUE"] != "."]
    (_, previous), (as_of, latest) = sorted(quoted)[-2:]
    return point(latest, previous, as_of)


def german_bund() -> dict:
    return {
        name: last_two(fetch(BUNDESBANK.format(tenor=tenor), accept=BUNDESBANK_CSV), ";")
        for name, tenor in {"2y": "02", "10y": "10"}.items()
    }


def ecb_deposit() -> dict:
    return last_two(fetch(ECB_DEPOSIT), ",")


SOURCES = {
    "us_nominal": us_nominal,
    "us_real": us_real,
    "fed_funds": fed_funds,
    "german_bund": german_bund,
    "ecb_deposit": ecb_deposit,
}


def collect() -> dict:
    return run_all(SOURCES)


if __name__ == "__main__":
    print(json.dumps(collect(), indent=2))
