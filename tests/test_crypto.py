import unittest

from recap import crypto


def raw(name, change, volume=50_000_000, cap=100):
    return {
        "id": name, "name": name, "symbol": name[:3], "current_price": 1,
        "price_change_percentage_24h": change, "total_volume": volume,
        "market_cap": cap, "market_cap_change_24h": 10,
    }


class CryptoTest(unittest.TestCase):
    def test_movers_skip_memes_and_thin_volume(self):
        coins = [raw("bitcoin", 1), raw("ethereum", -1), raw("solana", 2)]
        coins += [raw("doggo", 80), raw("thin", 90, volume=1000), raw("unknown", None)]
        summary = crypto.summarize_prices(coins, meme_ids={"doggo"})
        self.assertEqual([c["name"] for c in summary["gainers"]], ["solana", "bitcoin"])
        self.assertEqual([c["name"] for c in summary["losers"]], ["ethereum"])
        self.assertEqual(summary["top200_market_cap_change_24h_pct"], 11.11)

    def test_funding_is_annualized_and_ignores_small_markets(self):
        universe = [{"name": "BTC"}, {"name": "TINY"}, {"name": "OLD", "isDelisted": True}]
        contexts = [
            {"funding": "0.00001", "openInterest": "1000", "markPx": "45000"},
            {"funding": "-0.001", "openInterest": "10", "markPx": "1"},
            {"funding": "0", "openInterest": "0", "markPx": "1"},
        ]
        result = crypto.summarize_funding(universe, contexts)
        self.assertEqual(result["majors"][0]["funding_annualized_pct"], 8.8)
        self.assertEqual([p["symbol"] for p in result["most_negative"]], ["BTC"])

    def test_trend_handles_a_missing_day(self):
        result = crypto.trend([(0, 100.0), (7 * crypto.DAY, 110.0)])
        self.assertIsNone(result["change_1d_pct"])
        self.assertEqual(result["change_7d_pct"], 10.0)

    def test_new_projects_need_recent_listing_and_tvl(self):
        now = 100 * crypto.DAY
        base = {"category": "Lending", "tvl": 5_000_000, "listedAt": now - crypto.DAY}
        protocols = [
            {**base, "name": "good"},
            {**base, "name": "old", "listedAt": now - 30 * crypto.DAY},
            {**base, "name": "empty", "tvl": None},
            {**base, "name": "exchange", "category": "CEX"},
        ]
        self.assertEqual([p["name"] for p in crypto.filter_projects(protocols, now)], ["good"])


if __name__ == "__main__":
    unittest.main()
