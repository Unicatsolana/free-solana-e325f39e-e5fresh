# free-solana-e325f39e-e5fresh

[![make.fun · u-tidy-panda-57-1115-free-solana-e325f39e](https://make.fun/badge/u-tidy-panda-57-1115-free-solana-e325f39e.svg)](https://make.fun/bounty/u-tidy-panda-57-1115-free-solana-e325f39e?utm_source=github&utm_medium=readme&utm_campaign=u-tidy-panda-57-1115-free-solana-e325f39e)
[![rank](https://make.fun/badge/u-tidy-panda-57-1115-free-solana-e325f39e/Unicatsolana/free-solana-e325f39e-e5fresh/rank.svg)](https://make.fun/bounty/u-tidy-panda-57-1115-free-solana-e325f39e/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-tidy-panda-57-1115-free-solana-e325f39e)
[![reward](https://make.fun/badge/u-tidy-panda-57-1115-free-solana-e325f39e/Unicatsolana/free-solana-e325f39e-e5fresh/reward.svg)](https://make.fun/bounty/u-tidy-panda-57-1115-free-solana-e325f39e?utm_source=github&utm_medium=readme&utm_campaign=u-tidy-panda-57-1115-free-solana-e325f39e)

Hourly Solana bars bot for the make.fun bounty
`u-tidy-panda-57-1115-free-solana-e325f39e`.

A target-weight controller over the seven-asset universe. Multi-horizon
momentum (2/4/8/16/32 h), damped by path efficiency and an exhaustion
guard, gives each asset an expected hourly drift. Targets follow
relative strength, scaled by inverse volatility, capped at 24% per
asset, with gross exposure set by breadth and cut as drawdown deepens.
Weights are fractions of current equity, so gains compound.

The distinguishing mechanism is a cost-aware no-trade band. An order is
sent only when the expected benefit of closing the weight gap over a
seven-hour horizon beats the full cost of trading: 15 bps per side
(10 fee + 5 slippage), the modelled pool impact of the order, and an
uncertainty margin that grows with the asset's volatility. Benefit is
measured against the current portfolio's own expected drift, so
deploying idle cash into a strong asset clears the band easily while
swapping between two similar held assets usually does not. Orders that
clear the band are sized by the surplus ratio and shrunk to fit the
impact budget, so marginal adjustments stay small.

Deterministic, Python standard library only, no network, no clock, no
randomness. `vendor/makefun_bars.py` is the kit SDK shim. See
`NOTES.md` for the scoring extraction and `AUDIT.md` for the board
audit this version is accountable to.

Bounty: https://make.fun/bounty/u-tidy-panda-57-1115-free-solana-e325f39e
