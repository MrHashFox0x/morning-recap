import io
import os
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError

from recap import telegram

FAKE = {"TELEGRAM_BOT_TOKEN": "123:abc", "TELEGRAM_CHAT_ID": "42"}


class TelegramTest(unittest.TestCase):
    def test_accepts_a_valid_message(self):
        text = '<b>S&amp;P 500</b> <i>up</i> (<a href="https://a.com?x=1">A</a>)'
        self.assertEqual(telegram.problems(text), [])

    def test_finds_broken_messages(self):
        for text in ("<b>open", "<h1>no</h1>", "S&P", '<a href="http://a.com">x</a>', "x" * 5000):
            self.assertTrue(telegram.problems(text), text[:20])

    def test_splits_on_separator_lines_only(self):
        text = "one --- still\n---\ntwo\n---\n"
        self.assertEqual(telegram.split_messages(text), ["one --- still", "two"])

    def test_waits_when_telegram_asks(self):
        busy = HTTPError("u", 429, "", None, io.BytesIO(b'{"parameters": {"retry_after": 7}}'))
        answers = [busy, io.BytesIO(b'{"result": {"ok": 1}}')]
        with patch.dict(os.environ, FAKE), \
                patch.object(telegram.urllib.request, "urlopen", side_effect=answers), \
                patch.object(telegram.time, "sleep") as sleep:
            self.assertEqual(telegram.call("sendMessage", {}), {"ok": 1})
        sleep.assert_called_once_with(7)

    def test_retries_a_cut_connection(self):
        answers = [URLError("closed"), io.BytesIO(b'{"result": {"ok": 1}}')]
        with patch.dict(os.environ, FAKE), \
                patch.object(telegram.urllib.request, "urlopen", side_effect=answers), \
                patch.object(telegram.time, "sleep"):
            self.assertEqual(telegram.call("sendMessage", {}), {"ok": 1})

    def test_does_not_repeat_a_refused_message(self):
        refused = HTTPError("u", 400, "", None, io.BytesIO(b'{"description": "bad"}'))
        with patch.dict(os.environ, FAKE), \
                patch.object(telegram.urllib.request, "urlopen", side_effect=refused) as urlopen:
            with self.assertRaises(telegram.TelegramError):
                telegram.call("sendMessage", {})
        self.assertEqual(urlopen.call_count, 1)

    def test_resumes_from_a_message(self):
        with patch.dict(os.environ, FAKE), patch.object(telegram.time, "sleep"), \
                patch.object(telegram, "call") as call:
            telegram.send(["one", "two", "three"], start=2)
        self.assertEqual([c.args[1]["text"] for c in call.call_args_list], ["two", "three"])

    def test_errors_hide_the_token(self):
        leak = ValueError("https://api.telegram.org/bot123:abc/x")
        with patch.dict(os.environ, FAKE), \
                patch.object(telegram.urllib.request, "urlopen", side_effect=leak) as urlopen:
            with self.assertRaises(telegram.TelegramError) as caught:
                telegram.call("sendMessage", {})
        self.assertNotIn("123:abc", str(caught.exception))
        self.assertIsNone(caught.exception.__context__)
        self.assertEqual(urlopen.call_count, 1)


if __name__ == "__main__":
    unittest.main()
