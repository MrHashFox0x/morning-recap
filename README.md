# morning-recap

Daily macro, markets, crypto, deals, tech and security recap, sent to Telegram in French.

- `python3 -m recap.collect` fetches every source into `out/`
- `PROMPT.md` explains how to write the recap from that data into `out/recap.html`
- `python3 -m recap.telegram --check` checks the format, without `--check` it sends the recap
- `python3 -m unittest` runs the tests

Needs Python 3.12 or later, no dependencies. Set `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` in the environment or in a local `.env` file.
Sources are listed in `SOURCES.md`.
