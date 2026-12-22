import json
import unittest
from datetime import datetime

from recap.calendar import PARIS, parse_calendar


def event(title, date, impact="High", country="USD"):
    return {"title": title, "country": country, "date": date, "impact": impact,
            "forecast": "", "previous": ""}


class CalendarTest(unittest.TestCase):
    def test_sorts_events_into_windows_in_paris_time(self):
        events = [
            event("past", "2026-12-23T01:00:00-05:00"),
            event("pce", "2026-12-23T08:30:00-05:00"),
            event("boj", "2026-12-23T20:05:00-05:00", country="JPY"),
            event("minor", "2026-12-23T09:00:00-05:00", impact="Low"),
            event("other", "2026-12-23T09:00:00-05:00", country="NZD"),
            event("later", "2026-12-24T08:30:00-05:00"),
            event("closed", "2026-12-23T00:30:00-05:00", impact="Holiday", country="JPY"),
        ]
        now = datetime(2026, 12, 23, 7, 37, tzinfo=PARIS)
        agenda = parse_calendar(json.dumps(events), now)
        titles = {key: [e["title"] for e in items] for key, items in agenda.items()}
        self.assertEqual(titles, {
            "next_24h": ["pce", "boj"], "later_this_week": ["later"], "holidays_next_24h": ["closed"],
        })
        self.assertEqual(agenda["next_24h"][0]["paris_time"], "2026-12-23 14:30")


if __name__ == "__main__":
    unittest.main()
