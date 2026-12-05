#!/usr/bin/env python3
"""BTC Ledger trading bot for make.fun harness btc-ledger/v1.

Protocol (verified from the competition's own rules,
GET /api/competitions/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4):
  * stdin: one JSON line per candle, in step order ETH, SOL, RAY:
      {"asset":"ETH","t":<close ms>,"open":"...","high":"...","low":"...",
       "close":"...","volume":"0"}   prices are integer strings in pBTC.
  * stdout: exactly one JSON decision per line, before the next line:
      {"action":"hold"} | {"action":"buy","pct":N} | {"action":"sell","pct":N}
      N a whole number 20..100 (percent of total holdings).
  * 1 BTC paper start, 0.3% fee per fill, fills at the next candle's open,
    288 steps of 15m candles. Score = final BTC x (1 - worst drawdown).
  * The bot keeps its own ledger (balance, positions, pending orders)
    replicating the house rules, because it gets no fill confirmations.
  * Deterministic: no randomness, no wall clock, no network, stdlib only.
    Two runs on the same feed give identical decisions.

Strategy (see STRATEGY.md): per-asset EMA trend-following with
drawdown control -- buy only on a confirmed fast-over-slow EMA cross,
exit on cross-down, a fixed stop, or a trailing stop; total exposure
capped so a reversal cannot carve a deep drawdown into the ledger.
"""

import json
import sys

# ---------------------------------------------------------------- parameters
DEFAULTS = {
    "FAST": 12,       # fast EMA span, in 15m closes
    "SLOW": 48,       # slow EMA span, in 15m closes
    "BUY_PCT": 50,    # buy size, percent of total holdings E
    "MAX_EXP": 100,   # cap on total position value, percent of E
    "STOP": 0.0,      # fixed stop: sell if close < entry x (1 - STOP); 0 = off
    "TRAIL": 0.05,    # trailing stop: sell if close < peak x (1 - TRAIL)
    "COOLDOWN": 0,    # steps to wait after a sell before rebuying asset
    "LATE_CUT": 0,    # stop opening buys this many steps before step 288
    "MIN_BARS": 48,   # closes needed before the first trade
    "EXIT_CROSS": 0,  # 1: exit on fast-under-slow cross-down; 0: stops only
    "ADD_GAIN": 0.0,  # before adding a 2nd position, require existing
                      # positions to be up this fraction over entry cost
}

ASSETS = ("ETH", "SOL", "RAY")
START_PBTC = 10 ** 12          # 1 BTC in pBTC
FEE_NUM = 9970                 # keep 99.70% after the 0.3% fee
FEE_DEN = 10000
SCALE = 10 ** 12               # pBTC per BTC; qty is counted in 1e-12 units


def value_pbtc(qty, price_pbtc):
    """value(q, p) = floor(q * p / 10^12), per the house rules."""
    return qty * price_pbtc // SCALE


class Bot:
    def __init__(self, params=None):
        self.p = dict(DEFAULTS)
        if params:
            self.p.update(params)
        self.balance = START_PBTC
        self.pos = {a: 0 for a in ASSETS}       # qty in 1e-12 units
        self.pending = []  # [asset, side, spend_or_qty] awaiting next open
        self.latest_close = {}
        self.ema_f = {}
        self.ema_s = {}
        self.prev_f = {}
        self.prev_s = {}
        self.bars = {a: 0 for a in ASSETS}
        self.entry_price = {}   # asset -> fill price (pBTC int)
        self.peak = {}          # asset -> highest close since entry
        self.cool_until = {a: -1 for a in ASSETS}
        self.step = -1
        self.last_t = None
        self.trades = 0

    # ------------------------------------------------------------ ledger
    def _pending_buy_spends(self):
        return sum(o[2] for o in self.pending if o[1] == "buy")

    def _fill_pending(self, asset, open_px):
        """Fill this asset's pending orders at this candle's open."""
        still = []
        for (a, side, arg) in self.pending:
            if a != asset:
                still.append((a, side, arg))
                continue
            if side == "buy":
                spend = arg
                qty = (spend * FEE_NUM // FEE_DEN) * SCALE // open_px
                if qty > 0:
                    self.balance -= spend
                    self.pos[asset] += qty
                    self.entry_price[asset] = open_px
                    self.peak[asset] = open_px
                    self.trades += 1
                # qty floors to 0: rejected at the fill, takes no BTC.
            else:  # sell
                qty = arg
                proceeds = value_pbtc(qty, open_px) * FEE_NUM // FEE_DEN
                self.balance += proceeds
                self.pos[asset] -= qty
                if self.pos[asset] <= 0:
                    self.pos[asset] = 0
                    self.entry_price.pop(asset, None)
                    self.peak.pop(asset, None)
                self.trades += 1
        self.pending = still

    def equity(self):
        e = self.balance
        for a, q in self.pos.items():
            if q and a in self.latest_close:
                e += value_pbtc(q, self.latest_close[a])
        return e

    def exposure_pct(self):
        e = self.equity()
        if e <= 0:
            return 0
        v = sum(value_pbtc(q, self.latest_close[a])
                for a, q in self.pos.items()
                if q and a in self.latest_close)
        return v * 100 // e

    # ------------------------------------------------------------ decisions
    def decide(self, line):
        asset = line["asset"]
        t = line["t"]
        if t != self.last_t:
            self.step += 1
            self.last_t = t
        open_px = int(line["open"])
        close_px = int(line["close"])

        # Fills for this asset happen at this candle's open, before its line.
        self._fill_pending(asset, open_px)

        # Update trend indicators with this candle's close.
        self.bars[asset] += 1
        self.latest_close[asset] = close_px
        af = 2.0 / (self.p["FAST"] + 1)
        as_ = 2.0 / (self.p["SLOW"] + 1)
        if asset not in self.ema_f:
            self.ema_f[asset] = float(close_px)
            self.ema_s[asset] = float(close_px)
            self.prev_f[asset] = float(close_px)
            self.prev_s[asset] = float(close_px)
        else:
            self.prev_f[asset] = self.ema_f[asset]
            self.prev_s[asset] = self.ema_s[asset]
            self.ema_f[asset] += af * (close_px - self.ema_f[asset])
            self.ema_s[asset] += as_ * (close_px - self.ema_s[asset])

        if self.bars[asset] < self.p["MIN_BARS"]:
            return {"action": "hold"}

        f, s = self.ema_f[asset], self.ema_s[asset]
        pf, ps = self.prev_f[asset], self.prev_s[asset]
        cross_up = pf <= ps and f > s
        cross_down = pf >= ps and f < s
        holding = self.pos[asset] > 0

        # --- exits first: cross-down, fixed stop, trailing stop
        if holding:
            if asset in self.peak and close_px > self.peak[asset]:
                self.peak[asset] = close_px
            stop_hit = (self.p["STOP"] > 0 and asset in self.entry_price
                        and close_px < self.entry_price[asset]
                        * (1.0 - self.p["STOP"]))
            trail_hit = (self.p["TRAIL"] > 0 and asset in self.peak
                         and close_px < self.peak[asset]
                         * (1.0 - self.p["TRAIL"]))
            if (cross_down and self.p["EXIT_CROSS"]) or stop_hit or trail_hit:
                return self._sell(asset)
            return {"action": "hold"}

        # --- entries: only on a fast-over-slow cross-up (one clean signal
        # per trend, no chasing). When already exposed, a second asset is
        # added only while the existing book is up ADD_GAIN over its
        # entry cost -- in chop the first buy stays the only buy.
        if not cross_up:
            return {"action": "hold"}
        if self.exposure_pct() > 0 and self.p["ADD_GAIN"] > 0:
            cost = sum(q * self.entry_price[a]
                       for a, q in self.pos.items()
                       if q and a in self.entry_price)
            val = sum(value_pbtc(q, self.latest_close[a])
                      for a, q in self.pos.items()
                      if q and a in self.latest_close)
            if cost <= 0 or val < cost * (1.0 + self.p["ADD_GAIN"]):
                return {"action": "hold"}
        if self.step >= 288 - self.p["LATE_CUT"]:
            return {"action": "hold"}
        if self.step < self.cool_until[asset]:
            return {"action": "hold"}

        e = self.equity()
        room = self.p["MAX_EXP"] - self.exposure_pct()
        affordable = (self.balance - self._pending_buy_spends()) * 100 // e
        n = min(self.p["BUY_PCT"], room, affordable)
        if n < 20:
            return {"action": "hold"}
        spend = e * n // 100
        if spend <= 0 or spend > self.balance - self._pending_buy_spends():
            return {"action": "hold"}
        self.pending.append((asset, "buy", spend))
        return {"action": "buy", "pct": n}

    def _sell(self, asset):
        """Sell the whole position (pct 100 always closes it)."""
        e = self.equity()
        qty = self.pos[asset]
        if qty <= 0:
            return {"action": "hold"}
        # House rule: amount = floor(floor(E*100/100)*1e12/latest close),
        # or the whole position when that is as much or more. pct 100
        # always resolves to the whole position.
        self.pending.append((asset, "sell", qty))
        self.cool_until[asset] = self.step + self.p["COOLDOWN"] + 1
        return {"action": "sell", "pct": 100}


def main():
    bot = Bot()
    out = sys.stdout
    for raw in sys.stdin:
        raw = raw.strip()
        if not raw:
            continue
        try:
            line = json.loads(raw)
        except ValueError:
            out.write(json.dumps({"action": "hold"}) + "\n")
            out.flush()
            continue
        try:
            decision = bot.decide(line)
        except Exception:
            decision = {"action": "hold"}
        out.write(json.dumps(decision) + "\n")
        out.flush()


if __name__ == "__main__":
    main()
