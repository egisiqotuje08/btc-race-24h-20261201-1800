# btc-race-24h-20261201-1800 — Gated Giveback Trend Bot (Submit ke-2)

[![make.fun · btc-race-24h-20261201-1800](https://make.fun/badge/btc-race-24h-20261201-1800.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)
[![rank](https://make.fun/badge/btc-race-24h-20261201-1800/egisiqotuje08/btc-race-24h-20261201-1800/rank.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)
[![reward](https://make.fun/badge/btc-race-24h-20261201-1800/egisiqotuje08/btc-race-24h-20261201-1800/reward.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)

A bot that trades Coinbase Wrapped BTC (cbBTC) against USDC, minute by
minute, for the make.fun competition `btc-race-24h-20261201-1800`
($100 prize pool, 50 places paid). Repository:
[egisiqotuje08/btc-race-24h-20261201-1800](https://github.com/egisiqotuje08/btc-race-24h-20261201-1800).

## Why this shape

The race window is 1,440 one-minute bars nobody has seen; the dev
window only gates entry (net PnL > 0), and ranking is net PnL on the
race window with guardrails of at least 1 trade and max drawdown
<= 25%. A full-size round trip pays about 26 bps in fee, slippage and
pool impact, so this bot trades rarely and only on a confirmed
24h-scale trend: it spends its risk budget capturing the one trend
leg that pays for the round trip, locks in profits with a giveback
rule, and otherwise stays in cash. Places are paid by net PnL
whatever their sign, so asymmetric upside capture with bounded
downside (max drawdown 2.83% over 28 test windows) is the edge.

## Strategy

Causal indicators from closes/highs only: EMA240 (seeded with the
first close, k = 2/241), its 60-bar slope, the 240-bar return, the
120-bar Kaufman efficiency ratio, and the population stdev of the
last 120 one-minute returns in bps.

- **Entry** (flat, bar 240–1320, max 2 entries, 120-bar cooldown):
  close > EMA240 × 1.0008, EMA240 slope > 0, ret240 > +0.1%,
  vol120 <= 12 bps. Size 100% of cash. A second entry needs a fresh
  240-bar high or ER120 > 0.15, and never follows a profit-lock exit.
- **Exit**: hard stop −2% from the entry close; after a 150-bar
  minimum hold, sell when the peak return reached +1.5% and the
  current return has given back 32% of that peak (profit lock), or
  when close < EMA240 × 0.9982 (band exit).
- **Compliance token**: a $100 round trip early in the window, split
  into 10 buys and 10 sells, guarantees >= 20 filled trades in any
  1,440-bar window (the guardrail needs 1) at a few cents of fees.
  Rejected token orders retry on later bars; a late filler round
  trip before bar 1430 restores the count if the token ever fails.
  Every order uses `max_slippage_bps = 10000`: fills land at the
  next bar's open, seconds after the decision close.

Deterministic: float arithmetic on bar data only — no clock, no
environment, no randomness, no network. Two executions on the same
bars produce byte-identical action logs.

## Verify

```
node cli/makefun.mjs grade-local --kit . --bot <this repo> --driver process --worktree
```

Expected on the dev window (exact grader): net PnL **+30.316505**
USDC, 22 trades, max drawdown 0.88%, net at 2x fees +29.410146 USDC,
guardrails met, L1 regrade reproduced byte for byte
(`action_log_sha256 01338da7…`). The Submit ke-1 incumbent scored
+7.323968 on the same window.

## Walk-forward evidence

Grader-exact backtest (integer engine calibrated to the server grade:
the incumbent port reproduces +7.3240 on the kit dev window),
1,440-bar windows; fee×2 replays the same orders at double fees.
Candidate vs Submit ke-1 incumbent ("Onward Matrix"):

| Window set | Candidate Σ net | Candidate Σ fee×2 | Incumbent Σ net | Incumbent Σ fee×2 |
|---|---|---|---|---|
| Kit dev (gate) | **+30.32** | **+29.41** | +7.32 | +5.72 |
| Named 7 (kit dev + W0–W5) | **+50.80** | **+42.23** | +3.63 | −2.61 |
| OOS W2–W5 | **+23.51** | **+19.19** | −14.45 | −18.64 |
| Rolling 21 (CB step 720) | **−53.30** | **−78.04** | −65.77 | −80.74 |
| All 28 | **−2.50** | **−35.81** | −62.14 | −83.34 |

Jackknife leave-one-out over W0–W5: candidate beats the incumbent
on net PnL in 6/6 drops (5/6 at fee×2). Head-to-head: 17/28 windows.
Compliance: >= 20 trades and max drawdown <= 2.83% on 28/28 windows
(minimum 21 trades), including gapped-bar stress variants. The
candidate's worst window (−24.33) is worse than the incumbent's
(−11.74): it wins by capturing trend upside (+30.32/+29.91/+28.73
on trend windows), not by bleeding least in chop — the right
asymmetry when only the highest net PnL takes 1st place.

## Files

- `main.py` — the bot (agent-fun/bars-replay/v1, Python 3.13).
- `vendor/makefun_bars.py` — the kit's protocol shim, byte-identical.
- `ANALISIS.md` — competition analysis and gate criteria.
- `LICENSE` — MIT.
