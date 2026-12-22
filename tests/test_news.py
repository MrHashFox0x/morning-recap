import json
import unittest
from unittest.mock import patch

from recap import news

RSS = """<?xml version="1.0"?><rss xmlns:media="http://search.yahoo.com/mrss/"><channel>
<item><title><![CDATA[Fed &amp; markets]]></title><link>https://a.com/1</link>
<description>&lt;p&gt;Rates &lt;b&gt;up&lt;/b&gt;&lt;/p&gt;</description>
<pubDate>Tue, 22 Dec 2026 04:21 GMT</pubDate></item>
<item><title>No date</title><link>https://a.com/2</link></item></channel></rss>"""
ATOM = """<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Hello</title>
<link rel="alternate" href="https://b.com/1"/><published>2026-12-22T06:21:00+02:00</published>
</entry></feed>"""


def article(source, title, published=0.0):
    return {"source": source, "title": title, "summary": "", "url": f"https://{source}/{title}",
            "published": published}


class NewsTest(unittest.TestCase):
    def test_reads_rss_and_atom_with_the_same_clock(self):
        rss, atom = news.parse_feed(RSS, "A"), news.parse_feed(ATOM, "B")
        self.assertEqual(len(rss), 1)
        self.assertEqual((rss[0]["title"], rss[0]["summary"]), ("Fed & markets", "Rates up"))
        self.assertEqual(atom[0]["url"], "https://b.com/1")
        self.assertEqual(rss[0]["published"], atom[0]["published"])

    def test_empty_feed_is_an_error(self):
        with self.assertRaises(ValueError):
            news.parse_feed("<rss><channel></channel></rss>", "A")

    def test_dead_feed_is_an_error(self):
        with patch.object(news, "fetch", return_value=RSS), \
                patch.object(news.time, "time", return_value=1_798_000_000 + 60 * news.DAY):
            with self.assertRaises(ValueError):
                news.read_feed("A", "url")

    def test_groups_the_same_story_and_ranks_it_first(self):
        stories = news.group_stories([
            article("x", "Oil jumps on Iran war fears", 3),
            article("y", "Bitcoin holds near 45K", 2),
            article("a", "Congress passes bill to ban prediction markets on war", 1),
            article("b", "US Congress passes bill banning prediction market bets on war", 0),
        ])
        self.assertEqual(set(stories[0]["links"]), {"a", "b"})
        self.assertEqual(len(stories), 3)

    def test_old_hacks_are_ignored(self):
        base = {"amount": 1, "chain": [], "technique": None, "source": ""}
        hacks = [{**base, "name": "new", "date": 9 * news.DAY}, {**base, "name": "old", "date": 0}]
        with patch.object(news, "fetch", return_value=json.dumps(hacks)):
            self.assertEqual([h["name"] for h in news.crypto_hacks(now=10 * news.DAY)], ["new"])


if __name__ == "__main__":
    unittest.main()
