"""Check out/recap.html and send it to Telegram, one message per section."""
import argparse
import html
import http.client
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RECAP = ROOT / "out" / "recap.html"
ALLOWED_TAGS = {"b", "i", "a"}
MAX_LENGTH = 4096  # Telegram's limit, applied here to the raw text to stay on the safe side.


class TelegramError(Exception):
    pass


def setting(name: str) -> str:
    """Read a setting from the environment, or from the local .env file."""
    if value := os.environ.get(name):
        return value.strip()
    env_file = ROOT / ".env"
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            key, separator, value = line.strip().removeprefix("export ").partition("=")
            if separator and key.strip() == name:
                return value.strip().strip("\"'")
    raise TelegramError(f"{name} is missing from the environment and from .env")


class TagChecker(HTMLParser):
    def __init__(self):
        super().__init__()
        self.open_tags: list[str] = []
        self.errors: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag not in ALLOWED_TAGS:
            self.errors.append(f"<{tag}> is not allowed")
        if tag == "a" and not (dict(attrs).get("href") or "").startswith("https://"):
            self.errors.append("link without an https address")
        self.open_tags.append(tag)

    def handle_endtag(self, tag):
        if not self.open_tags or self.open_tags.pop() != tag:
            self.errors.append(f"</{tag}> closes nothing")


def problems(message: str) -> list[str]:
    checker = TagChecker()
    checker.feed(message)
    checker.close()
    found = checker.errors + [f"<{tag}> is never closed" for tag in checker.open_tags]
    if len(message) > MAX_LENGTH:
        found.append(f"{len(message)} characters, the limit is {MAX_LENGTH}")
    if re.search(r"&(?!amp;|lt;|gt;|quot;)", message):
        found.append("unescaped &")
    return found


def split_messages(text: str) -> list[str]:
    return [part.strip() for part in re.split(r"(?m)^---\s*$", text) if part.strip()]


def call(method: str, payload: dict, attempts: int = 4) -> dict:
    token = setting("TELEGRAM_BOT_TOKEN")
    if not re.fullmatch(r"\d+:[\w-]+", token):
        raise TelegramError("TELEGRAM_BOT_TOKEN does not look like a BotFather token")
    request = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/{method}",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    for attempt in range(1, attempts + 1):
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                return json.load(response)["result"]
        except urllib.error.HTTPError as error:
            try:
                answer = json.loads(error.read())
            except ValueError:
                answer = {}
            reason = f"HTTP {error.code}: {answer.get('description', 'no description')}"
            if error.code != 429 and error.code < 500:
                break  # Telegram refused the message: the same request would fail again.
            wait = answer.get("parameters", {}).get("retry_after", 5 * attempt)
        except (OSError, http.client.HTTPException) as error:
            # The message may already be delivered, so a retry can send it twice.
            # That is rare, and better than a recap cut in the middle.
            reason = type(error).__name__
            wait = 5 * attempt
        except Exception as error:
            reason = type(error).__name__
            break
        if attempt < attempts:
            time.sleep(wait)
    # The token is in the URL, so the original error must never reach the logs.
    raise TelegramError(f"{method} failed, {reason}")


def find_chats() -> dict[int, str]:
    chats = {}
    for update in call("getUpdates", {}):
        if chat := update.get("message", {}).get("chat"):
            chats[chat["id"]] = chat["type"]
    return chats


def send(messages: list[str], start: int = 1) -> None:
    chat_id = setting("TELEGRAM_CHAT_ID")
    for number, message in enumerate(messages, 1):
        if number < start:
            continue
        try:
            call("sendMessage", {
                "chat_id": chat_id,
                "text": message,
                "parse_mode": "HTML",
                "link_preview_options": {"is_disabled": True},
            })
        except TelegramError as error:
            raise TelegramError(f"message {number}/{len(messages)}: {error}") from None
        time.sleep(1)  # Stay at about one message a second.


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="check the recap without sending it")
    parser.add_argument("--find-chat", action="store_true", help="list chats that wrote to the bot")
    parser.add_argument("--text", help="send this short plain message instead of the recap")
    parser.add_argument("--start", type=int, default=1, help="resume from this message number")
    options = parser.parse_args()
    try:
        if options.find_chat:
            print(find_chats() or "no chat found: send a message to the bot first")
            return 0
        if options.text:
            messages = [html.escape(options.text, quote=False)]
        else:
            messages = split_messages(RECAP.read_text())
        errors = [f"message {i}: {p}" for i, m in enumerate(messages, 1) for p in problems(m)]
        if errors or not messages:
            print("\n".join(errors) or "the recap is empty")
            return 1
        if options.check:
            print(f"{len(messages)} messages, format ok")
            return 0
        if not 1 <= options.start <= len(messages):
            print(f"--start must be between 1 and {len(messages)}")
            return 1
        send(messages, options.start)
        print(f"{len(messages) - options.start + 1} messages sent")
        return 0
    except (TelegramError, OSError) as error:
        print(error, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
