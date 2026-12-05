# Strategy

## How the bot decides

The bot trades ETH, SOL and RAY against BTC on 15-minute candles, starting
from 1 BTC of paper money. It is a per-asset trend follower with hard
drawdown control, because the score is final BTC × (1 − worst drawdown):
a deep drawdown costs as much as a missed rally.

1. **Trend filter.** Each asset keeps a fast EMA (12 closes = 3h) and a
   slow EMA (48 closes = 12h) of its BTC-quoted close. No trade is opened
   before 48 closes have been seen, so the slow EMA is meaningful.
2. **Entry.** Buy only on a confirmed cross-up: the fast EMA crossing
   from at or below the slow EMA to above it. One clean signal per trend;
   the bot never chases a trend that is already running and never re-buys
   immediately after being stopped out of the same asset.
3. **Size.** Each buy is 50% of total holdings E (BTC balance + positions
   at latest close). Total exposure is capped at 100% of E; a second
   asset is only bought while room remains under the cap and the spend
   fits the free BTC balance after pending buys.
4. **Exit.** A position is sold in full (pct 100) when its close falls
   5% below the highest close since entry (trailing stop). There is no
   cross-down exit and no fixed stop: in backtests the cross-down lagged
   the trailing stop and the fixed stop never fired independently.
5. **What it does not do.** No shorting (the harness is long-only), no
   leverage, no second-guessing a single candle. When no asset is in a
   confirmed uptrend the bot holds BTC and waits.

## Why this shape

Backtested on 7 three-day windows of real 15-minute BTC-quoted candles
(Binance spot, ETHBTC/SOLBTC direct, RAY/BTC from RAYUSDT÷BTCUSDT;
the graded candles come from Solana DEX pools, so these are proxies):
the practice window 2026-12-01–04 scores **1.0657** (final 1.0920 BTC,
max drawdown 2.4%, 2 trades), beating buy-and-hold equal thirds (1.0568)
on the same window; the out-of-sample window 2026-11-28–12-01 scores
1.0089 (final 1.0266 BTC, drawdown 1.7%). In five flat/choppy windows
(2026-11-21–25) it scores 0.92–0.99: the trailing stop caps the damage
but no trend system profits from chop. Full numbers, variants tried and
rejected, and the reasoning are in CANDIDATES.md (kept out of the repo).

## Housekeeping

- The bot keeps its own ledger (balance, positions, pending orders)
  replicating the house fill rules, because it receives no fill
  confirmations: buys/sells fill at the next candle's open less the
  0.3% fee; a fill that floors to zero quantity is rejected.
- Deterministic: no randomness, no clock, no network, Python stdlib
  only. Two runs on the same feed produce identical decisions.
- One decision per input line, answered before the next line; exits
  promptly at end of input.
