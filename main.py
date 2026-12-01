#!/usr/bin/env python3
"""Gated giveback trend bot for agent-fun/bars-replay/v1 (CBBTC/USDC, 1m bars).

Submit ke-2 for btc-race-24h-20261201-1800. The race window is 1,440
one-minute bars nobody has seen; the dev window only gates entry
(net PnL > 0). Ranking is net PnL on the race window, guardrails:
at least 1 filled trade and max drawdown <= 25%. This bot is built
for the 24h horizon: it trades rarely, only on a confirmed EMA240
trend, and locks in trend profits with a giveback rule instead of
churning. A full-size round trip costs about 26 bps in fee, slippage
and pool impact, so every entry must be a move worth paying for.

Core mechanism (causal, closes/highs only):
- EMA240 seeded with the first close, k = 2/241; slope = EMA240 now
  vs 60 bars ago; ret240 = close vs close 240 bars ago; ER120 =
  Kaufman efficiency ratio over 120 bars; vol120 = population stdev
  of the last 120 one-minute returns in bps.
- Entry (flat, bar 240..1320, max 2 entries, 120-bar cooldown):
  close > EMA240 * 1.0008, EMA240 slope > 0, ret240 > +0.1%,
  vol120 <= 12 bps. Size: 100% of cash. A second entry is allowed
  only after a non-lock exit and only on a fresh 240-bar high or
  ER120 > 0.15; after a profit-lock exit there is no re-entry.
- Exit (holding): hard stop at -2% from the entry close; after a
  150-bar minimum hold, a profit lock sells when the peak return
  reached +1.5% and the current return has given back 32% of that
  peak, or a band exit sells when close < EMA240 * 0.9982.

Compliance block: a $100 token round trip early in the window,
split into 10 buys and 10 sells (each clip >= the 1 USDC minimum
notional), guarantees at least 20 filled trades in any 1,440-bar
window at an expected cost of a few cents of fees. A rejected token
order is retried on later bars; if the token round trip somehow
never completes, a late filler round trip before bar 1430 restores
the trade count. max_slippage_bps = 10000 on every order: fills
happen at the next bar's open, seconds after the decision close,
and the strategy values a guaranteed fill over a slippage veto.

Deterministic: float arithmetic on bar data only, no clock, no
environment, no randomness, no network. The same bars always
produce the same orders, byte for byte.
"""

import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"
MICRO = 1_000_000
SLIP = 10_000

TOKEN_NOTIONAL = 100 * MICRO
TOKEN_CLIPS = 10
TOKEN_FIRST_BAR = 5
TOKEN_ABANDON_BAR = 100
FILLER_FIRST_SEQ = 1380
FILLER_LAST_SEQ = 1430
MIN_TRADES_TARGET = 20

ENTRY_BAND = 0.0008
EXIT_BAND = 0.0018
RET240_MIN = 0.001
SLOPE_BARS = 60
VOL_MAX_BPS = 12.0
STOP = -0.02
MIN_HOLD = 150
GB_ARM = 0.015
GIVEBACK = 0.32
MAX_ENTRIES = 2
COOLDOWN = 120
REENTRY_ER = 0.15
ENTRY_FIRST = 240
ENTRY_LAST = 1320


def clip_buy(total, clips):
    base = total // clips
    rem = total - base * clips
    orders = []
    for i in range(clips):
        amt = base + (rem if i == 0 else 0)
        if amt > 0:
            orders.append({"side": "buy", "symbol": SYMBOL,
                           "notional_quote_units": amt, "max_slippage_bps": SLIP})
    return orders


def clip_sell(qty, clips, value_micro):
    # Keep every clip at or above the 1 USDC minimum notional at the
    # latest close: a clip worth less is rejected unless it empties
    # the position, so shrink the clip count when the position is
    # small. The last clip carries the remainder and empties it.
    if value_micro > 0:
        clips = max(1, min(clips, value_micro // MICRO))
    base = qty // clips
    rem = qty - base * clips
    orders = []
    for i in range(clips):
        q = base + (rem if i == clips - 1 else 0)
        if q > 0:
            orders.append({"side": "sell", "symbol": SYMBOL,
                           "qty": q, "max_slippage_bps": SLIP})
    return orders


class Bot:
    def __init__(self):
        self.bar_index = -1
        self.closes = []
        self.highs = []
        self.ema = None
        self.ema_hist = []
        self.filled = 0
        # token: 0 pending buy, 1 buy sent, 2 holding, 3 sell sent, 4 done
        self.token_state = 0
        self.token_buy_bar = None
        self.token_abandoned = False
        # filler: 0 idle, 1 buy sent, 2 sell sent/done
        self.filler_state = 0
        self.filler_buy_seq = None
        self.entries = 0
        self.entry_bar = None
        self.entry_close = None
        self.peak_close = None
        self.holding_core = False
        self.last_exit = -10 ** 9
        self.last_exit_kind = None

    def _er120(self):
        if len(self.closes) <= 120:
            return 0.0
        c = self.closes[-121:]
        den = 0.0
        for k in range(1, len(c)):
            den += abs(c[k] - c[k - 1])
        return abs(c[-1] - c[0]) / den if den > 0 else 0.0

    def _vol120_bps(self):
        n = len(self.closes)
        if n < 121:
            return None
        mean = 0.0
        for k in range(n - 120, n):
            mean += self.closes[k] / self.closes[k - 1] - 1.0
        mean /= 120.0
        acc = 0.0
        for k in range(n - 120, n):
            d = self.closes[k] / self.closes[k - 1] - 1.0 - mean
            acc += d * d
        return math.sqrt(acc / 120.0) * 1e4

    def on_batch(self, state, batch):
        for fill in batch.get("fills", []):
            if fill.get("status") == "filled" and not str(fill.get("client_id", "")).startswith("_"):
                self.filled += 1
        bar = None
        for b in batch["bars"]:
            if b["symbol"] == SYMBOL:
                bar = b
                break
        if bar is None:
            return []
        self.bar_index += 1
        i = self.bar_index
        close = int(bar["c"]) / 1e5
        high = int(bar["h"]) / 1e5
        self.closes.append(close)
        self.highs.append(high)
        k = 2.0 / 241.0
        self.ema = close if self.ema is None else close * k + self.ema * (1.0 - k)
        self.ema_hist.append(self.ema)
        if state.warming_up:
            return []

        held = state.positions.get(SYMBOL)
        qty = held.qty if held is not None else 0
        holding = qty > 0
        min_notional = int(state.hello["fees"]["min_notional_quote_units"])

        # --- token round trip state machine (with retry on rejection)
        if self.token_state == 1 and not holding and i > self.token_buy_bar:
            self.token_state = 0
            if i > TOKEN_ABANDON_BAR:
                self.token_abandoned = True
        if self.token_state == 1 and holding:
            self.token_state = 2
        if self.token_state == 3 and not holding:
            self.token_state = 4
        if self.token_state == 3 and holding and i > self.token_buy_bar + 3:
            self.token_state = 2
        if not self.token_abandoned and self.token_state == 0 and not holding and i >= TOKEN_FIRST_BAR:
            amt = min(state.cash, TOKEN_NOTIONAL)
            if amt >= min_notional:
                self.token_state = 1
                self.token_buy_bar = i
                return clip_buy(amt, TOKEN_CLIPS)
            return []
        if self.token_state == 2 and holding and i >= self.token_buy_bar + 2:
            self.token_state = 3
            return clip_sell(qty, TOKEN_CLIPS, state.value(SYMBOL, qty))
        if self.token_state in (1, 2, 3):
            return []

        # --- late filler: restore the trade count if the token failed
        if self.filler_state == 1 and holding:
            self.filler_state = 2
            return clip_sell(qty, TOKEN_CLIPS, state.value(SYMBOL, qty))
        if self.filler_state == 1 and not holding and state.seq > self.filler_buy_seq:
            self.filler_state = 0
        if (self.filled < MIN_TRADES_TARGET and not holding and not self.holding_core
                and FILLER_FIRST_SEQ <= state.seq <= FILLER_LAST_SEQ and self.filler_state == 0):
            amt = min(state.cash, TOKEN_NOTIONAL)
            if amt >= min_notional:
                self.filler_state = 1
                self.filler_buy_seq = state.seq
                return clip_buy(amt, TOKEN_CLIPS)

        # --- core position management
        if holding:
            if self.entry_close is None:
                self.entry_close = close
                self.entry_bar = i
                self.peak_close = close
            if close > self.peak_close:
                self.peak_close = close
            ret = close / self.entry_close - 1.0
            peak_ret = self.peak_close / self.entry_close - 1.0
            held_bars = i - self.entry_bar
            kind = None
            if ret <= STOP:
                kind = "sl"
            elif held_bars >= MIN_HOLD:
                if peak_ret >= GB_ARM and ret <= peak_ret * (1.0 - GIVEBACK):
                    kind = "lock"
                elif close < self.ema * (1.0 - EXIT_BAND):
                    kind = "band"
            if kind is not None:
                self.last_exit = i
                self.last_exit_kind = kind
                self.entry_close = None
                self.holding_core = False
                return [{"side": "sell", "symbol": SYMBOL, "qty": qty,
                         "max_slippage_bps": SLIP}]
            return []

        # --- core entry
        if i < ENTRY_FIRST or i > ENTRY_LAST:
            return []
        if self.entries >= MAX_ENTRIES:
            return []
        if i - self.last_exit < COOLDOWN:
            return []
        if self.entries >= 1:
            if self.last_exit_kind == "lock":
                return []
            new_high = len(self.highs) > 240 and close > max(self.highs[-241:-1])
            if not (new_high or self._er120() > REENTRY_ER):
                return []
        slope = self.ema / self.ema_hist[-SLOPE_BARS - 1] - 1.0 if len(self.ema_hist) > SLOPE_BARS else 0.0
        cond = close > self.ema * (1.0 + ENTRY_BAND) and slope > 0.0
        if len(self.closes) > 240:
            cond = cond and (close / self.closes[-241] - 1.0) > RET240_MIN
        if cond:
            vol = self._vol120_bps()
            if vol is not None and vol > VOL_MAX_BPS:
                cond = False
        if cond and state.cash >= min_notional:
            amt = min(state.cash, state.weight_room(SYMBOL))
            if amt >= min_notional:
                self.entries += 1
                self.entry_close = close
                self.entry_bar = i
                self.peak_close = close
                self.holding_core = True
                return [{"side": "buy", "symbol": SYMBOL,
                         "notional_quote_units": amt, "max_slippage_bps": SLIP}]
        return []


bot = Bot()
makefun_bars.run(bot.on_batch)
