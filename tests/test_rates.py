import unittest
from unittest.mock import patch

from recap import rates, runner

HEADER = 'Date,"2 Yr","10 Yr","30 Yr"\n'


class RatesTest(unittest.TestCase):
    def test_changes_and_slope_in_basis_points(self):
        text = HEADER + "12/18/2026,4.81,4.98,5.37\n12/21/2026,4.86,5.02,5.41\n"
        with patch.object(rates, "fetch", return_value=text):
            curve = rates.us_nominal()
        self.assertEqual(curve["10y"], {"value_pct": 5.02, "change_bp": 4.0, "as_of": "2026-12-21"})
        self.assertEqual(curve["slope_2s10s"]["value_bp"], 16.0)
        self.assertEqual(curve["slope_2s10s"]["change_bp"], -1.0)

    def test_january_uses_last_year_for_previous_close(self):
        files = [HEADER + "01/04/2027,4.90,5.00,5.40\n", HEADER + "12/31/2026,4.80,4.95,5.35\n"]
        with patch.object(rates, "fetch", side_effect=files):
            self.assertEqual(rates.us_nominal()["2y"]["change_bp"], 10.0)

    def test_bund_skips_days_without_quote(self):
        text = "TIME_PERIOD;OBS_VALUE\n2026-12-18;3.27\n2026-12-19;.\n2026-12-20;.\n2026-12-21;3.28\n"
        with patch.object(rates, "fetch", return_value=text):
            bund = rates.german_bund()
        self.assertEqual(bund["10y"], {"value_pct": 3.28, "change_bp": 1.0, "as_of": "2026-12-21"})

    def test_broken_source_is_reported(self):
        def broken():
            raise TimeoutError("slow")

        self.assertEqual(runner.run(broken), {"ok": False, "error": "TimeoutError: slow"})


if __name__ == "__main__":
    unittest.main()
