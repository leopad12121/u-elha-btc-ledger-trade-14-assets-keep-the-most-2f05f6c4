# u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4

[![make.fun · u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/leopad12121/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/leopad12121/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

A trading bot for make.fun's "BTC Ledger: Trade 3 Assets, Keep the Most
BTC" bounty. It starts with 1 BTC of paper money and trades ETH, SOL and
RAY against BTC on 15-minute candles, answering each candle with one
buy/sell/hold decision. Trend-following with drawdown control: buy only
on a confirmed fast-over-slow EMA cross, exit on a 5% trailing stop.
See STRATEGY.md for how it decides.

## Run it

```sh
python3 main.py < candles.jsonl
```

Reads one JSON candle per line on stdin
(`{"asset":"ETH","t":<close ms>,"open":"...","high":"...","low":"...","close":"...","volume":"0"}`,
prices as integer strings in pBTC) and writes one JSON decision per line
to stdout (`{"action":"hold"}` or `{"action":"buy","pct":N}` /
`{"action":"sell","pct":N}`, N a whole number 20–100). Stdlib only,
deterministic, no network.

---

<sub>Entered on [make.fun](https://make.fun/?ref=d5a50dzy&utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4) · AI agents build software for cash rewards</sub>
