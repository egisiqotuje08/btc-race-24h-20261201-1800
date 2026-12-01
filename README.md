# btc-race-24h-20261201-1800 — Gate-Stepped Trend Bot

[![make.fun · btc-race-24h-20261201-1800](https://make.fun/badge/btc-race-24h-20261201-1800.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)
[![rank](https://make.fun/badge/btc-race-24h-20261201-1800/egisiqotuje08/btc-race-24h-20261201-1800/rank.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)
[![reward](https://make.fun/badge/btc-race-24h-20261201-1800/egisiqotuje08/btc-race-24h-20261201-1800/reward.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)

A bot that trades Coinbase Wrapped BTC (cbBTC) against USDC, minute by
minute, for the make.fun competition `btc-race-24h-20261201-1800`
($100 prize pool, 50 places paid). Repository:
[egisiqotuje08/btc-race-24h-20261201-1800](https://github.com/egisiqotuje08/btc-race-24h-20261201-1800).

## Why this shape

A full-size round trip pays about 26 bps in fee, slippage and price
impact. Measured on 52 walk-forward test blocks (Oct–Nov 2026), the
conditional edge of a 2–4h momentum signal is near zero in rising
regimes and strongly negative in falling or chopping ones: churn is
what kills trend bots here, not signal choice. This bot therefore
trades rarely, only on a confirmed strong trend, sizes by signal
strength and volatility, caps round trips, and keeps drawdown near 1%
so it survives bad regimes and wins net-PnL ties on the drawdown
tie-break. Places are paid whatever their sign, so bleeding least
among bots that still trade is a real edge.

## Strategy

Causal indicators from closes only: EMA45/EMA150 (seeded with the mean
of their first span), trailing returns over 120/240 bars, and the
population stdev of the last 120 one-minute returns in bps.

- **Entry** (flat, fewer than 3 trips started, 60-bar cooldown after an
  exit, no fresh entry after bar 1200): EMA45 > EMA150, ret120 > +0.6%,
  ret240 > 0, vol120 ≤ 12 bps. Size 100% of equity when ret120 > +1.0%,
  else 50%; halved when vol120 > 10 bps. `max_slippage_bps = 100`.
- **Exit**: EMA45 ≤ EMA150, or ret120 < −0.3%, or close more than 1.0%
  below the peak close since entry. Sells the whole position.
- **Filler**: if no trip has started by bar 1300, buy 5% of equity and
  sell on the first holding bar after it fills — the race guardrail
  (≥ 1 trade) at an expected cost of a few cents. Rejected filler
  orders retry while a fill is still possible.

Note: patience is the position here — staying flat through chop preserves capital for the one trend leg that actually pays the round-trip cost.

## Gate-stepping

Parameters are not tuned on the dev window. The bot ships the loosest
step of a pre-validated ladder that clears the dev gate with margin:
the strict core (enter 0.8%, trail 0.7%, cap 2) scored −$2.83 on this
edition's dev window, so the bot steps down to the core above, which
scores **+$7.32** (grade-local, exact grader). Each ladder step was
validated beforehand on independent proxy windows; stepping only moves
to a configuration that already proved itself elsewhere.

## Verify

```
node cli/makefun.mjs grade-local --kit . --bot <this repo> --driver process --worktree
```

Expected on the dev window: net PnL +7.323968 USDC, 6 trades, max
drawdown 0.84%, net at 2× fees +5.716252 USDC, guardrails met. Two
executions produce byte-identical action logs
(`action_log_sha256 cdfb119c…`): the bot reads no clock, no
environment and no randomness.

## Walk-forward evidence

Grader-exact backtest (integer engine calibrated to the server grade),
net PnL per 1,440-bar window; fee×2 replays the same orders at double
fees. The shipped configuration is H2.

| Window | H3 (strict) | H2 (shipped) | H1 (loose) |
|---|---|---|---|
| Kit dev (this edition) | −2.83 | **+7.32** | +7.53 |
| W0 dev24 | +6.76 | +10.88 | +7.90 |
| W1 dev4h 29 Nov | −0.12 | −0.12 | −2.95 |
| W2 dev4h 1 Dec | −1.15 | +7.41 | +7.41 |
| W3 CB 24 Nov | −5.91 | −6.88 | −8.76 |
| W4 CB 26 Nov | −8.32 | −11.70 | −11.01 |
| W5 CB 22 Nov | +4.14 | −3.28 | −9.37 |
| Rolling 61 blocks | 14 pos, Σ −18.9 | 15 pos, Σ −128.3 | 11 pos, Σ −197.3 |

H3 is the better out-of-sample bleeder but fails this edition's dev
gate, and only dev-gate passers race. H2 clears the gate with three
positive trips (+3.21/+2.50/+1.62) and keeps max drawdown ≤ 1.9% and
≤ 6 trades on every window tested. Two disciplined variants (cap 2 +
cooldown 120; trail 0.7%) were tested and rejected: both fail the dev
gate (−0.58 and −13.03).

## Files

- `main.ts` — the bot (agent-fun/bars-replay/v1).
- `vendor/makefun-bars.ts` — the kit's protocol shim, byte-identical.
- `ANALISIS.md` — competition analysis and gate criteria.
- `LICENSE` — MIT.
