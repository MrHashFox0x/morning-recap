# Sources

Every URL below answered from a laptop on 2026-12-22. None needs an API key.
The first cloud run, the same day, reached all of them except CNBC, since replaced by Investing.com, the New York Times and the Guardian.
Status: "in code" is used by a module, "planned" is tested but not wired yet.

## Rates (in code)
- US Treasury: nominal and real yield curves, official daily close. home.treasury.gov
- New York Fed: effective Fed funds rate and target range. markets.newyorkfed.org
- Bundesbank: German 2-year and 10-year yields, the euro area benchmark. api.statistiken.bundesbank.de
- ECB Data Portal: deposit rate only. data-api.ecb.europa.eu

## Markets and calendar (in code)
- Yahoo Finance: S&P 500 (index and future), Nasdaq, STOXX 600, CAC 40, DAX, Nikkei, Hang Seng, Shanghai, VIX, dollar index, EUR/USD, USD/JPY, and the most traded contract for gold, Brent, WTI, copper and the S&P 500 future. query1.finance.yahoo.com (unofficial, can break or rate limit)
- Forex Factory: economic calendar of the week with forecasts. nfs.faireconomy.media (unofficial)

## Macro and market news (in code)
- Federal Reserve press releases. federalreserve.gov
- ECB press releases. ecb.europa.eu
- Investing.com: economy and commodities news. investing.com
- New York Times Business. rss.nytimes.com
- Guardian Business. theguardian.com
- Financial Times Markets. ft.com (headlines, articles are paywalled)
- Wall Street Journal Markets. feeds.content.dowjones.io (headlines, articles are paywalled)
- MarketWatch bulletins. feeds.content.dowjones.io
- BBC Business. feeds.bbci.co.uk

## Crypto data (in code)
- CoinGecko: top 200 prices, movers without memecoins, BTC and ETH dominance. api.coingecko.com
- Hyperliquid: funding, open interest. api.hyperliquid.xyz
- DefiLlama: total TVL, dollar stablecoin supply, DEX volume, newly listed protocols. api.llama.fi, stablecoins.llama.fi
- Alternative.me: Fear and Greed index. api.alternative.me

## Crypto news and new projects (in code)
- The Block. theblock.co
- DL News. dlnews.com
- The Defiant. thedefiant.io
- Decrypt. decrypt.co
- Cointelegraph. cointelegraph.com

## M&A and VC (in code)
- Financial Times M&A. ft.com (headlines, articles are paywalled)
- Crunchbase News. news.crunchbase.com
- TechCrunch Venture. techcrunch.com
- Sifted: European startups. sifted.eu
- EU-Startups: European startups. eu-startups.com

## Tech (in code)
- TechCrunch. techcrunch.com
- Ars Technica. arstechnica.com
- The Verge. theverge.com
- Hacker News front page. hn.algolia.com

## Hacks and security (in code)
- DefiLlama Hacks: crypto hacks with amounts. api.llama.fi
- BleepingComputer. bleepingcomputer.com
- The Record. therecord.media
- The Hacker News. feeds.feedburner.com
- Krebs on Security. krebsonsecurity.com
- CISA KEV: vulnerabilities known to be exploited. cisa.gov

## Rejected
- CoinDesk RSS: blocked the request (HTTP 429).
- DefiLlama raises: paid API (HTTP 402).
- ECB yield curve: up to 18 s or more per call, and returned an older date on a later call.
- Yahoo generic futures (BZ=F, HG=F, ES=F): they mix two contracts on roll days. Brent showed +0.6% instead of +2.9% on 2026-12-22.
- CoinGecko global 24h market cap change: showed -3.1% while BTC was +0.2% and ETH -0.5%. Computed from the top 200 instead.
- Blockworks RSS: answers, but its last article is from January 2026.
- MarketWatch top stories: mostly personal finance advice.
- CNBC RSS: works from a laptop, blocks the cloud servers (HTTP 403).
