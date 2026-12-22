import unittest

from recap.collect import failures


class CollectTest(unittest.TestCase):
    def test_lists_failures_from_numbers_and_news(self):
        numbers = {"rates": {"bund": {"ok": False, "error": "x"}, "fed": {"ok": True, "data": {}}}}
        headlines = {
            "stories": {"tech": []},
            "failed_sources": {"ECB": "y"},
            "hacker_news": {"ok": True, "data": []},
            "crypto_hacks": {"ok": False, "error": "z"},
        }
        self.assertEqual(
            failures(numbers, headlines), ["rates.bund: x", "news.ECB: y", "news.crypto_hacks: z"]
        )


if __name__ == "__main__":
    unittest.main()
