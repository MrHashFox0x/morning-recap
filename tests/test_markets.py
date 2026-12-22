import json
import unittest
from datetime import date, datetime, timezone
from unittest.mock import patch
from urllib.error import HTTPError

from recap import markets
from recap.markets import next_contracts, parse_quote


def ts(day, hour):
    return datetime(2026, 12, day, hour, tzinfo=timezone.utc).timestamp()


def payload(last_bar, quoted_at, session, volume=0):
    return json.dumps({"chart": {"result": [{
        "meta": {
            "gmtoffset": 0, "regularMarketPrice": 110, "regularMarketTime": quoted_at,
            "currentTradingPeriod": {"regular": {"start": session[0], "end": session[1]}},
        },
        "timestamp": [ts(18, 9), ts(21, 9), ts(22, 9)],
        "indicators": {"quote": [{"close": [80, 100, last_bar], "volume": [volume, None, 0]}]},
    }]}})


class MarketsTest(unittest.TestCase):
    def test_empty_bar_today_still_compares_with_yesterday(self):
        text = payload(None, ts(22, 15), (ts(23, 9), ts(23, 15)))
        quote = parse_quote(text, now=ts(22, 20))
        self.assertEqual(quote["change_pct"], 10.0)
        self.assertEqual(quote["previous_session_change_pct"], 25.0)
        self.assertFalse(quote["live"])

    def test_open_then_closed_session(self):
        text = payload(110, ts(22, 12), (ts(22, 9), ts(22, 15)))
        self.assertEqual(parse_quote(text, now=ts(22, 12))["change_pct"], 10.0)
        self.assertTrue(parse_quote(text, now=ts(22, 12))["live"])
        self.assertFalse(parse_quote(text, now=ts(22, 16))["live"])

    def test_contract_names_cross_the_year(self):
        self.assertEqual(
            next_contracts("ES", "CME", "HMUZ", date(2026, 12, 22), count=3),
            ["ESZ26.CME", "ESH27.CME", "ESM27.CME"],
        )

    def test_future_skips_expired_and_picks_most_traded(self):
        session = (ts(22, 9), ts(22, 15))
        charts = [
            HTTPError("url", 404, "Not Found", None, None),
            payload(110, ts(22, 12), session, volume=10),
            payload(110, ts(22, 12), session, volume=500),
        ]
        names = ["BZZ26.NYM", "BZG27.NYM", "BZH27.NYM"]
        with patch.object(markets, "next_contracts", return_value=names), \
                patch.object(markets, "fetch", side_effect=charts):
            self.assertEqual(markets.future("BZ", "NYM", "")["contract"], "BZH27.NYM")


if __name__ == "__main__":
    unittest.main()
