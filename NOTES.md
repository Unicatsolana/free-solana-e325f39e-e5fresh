# NOTES — e5fresh

Bounty: `u-tidy-panda-57-1115-free-solana-e325f39e`, paid 10, free entry,
closes 2026-12-19T00:00Z. Built fresh in this session; no earlier entry
of ours was read or copied. `vendor/makefun_bars.py` is the kit SDK shim,
vendored as the kit instructs.

## Scoring (verbatim from RULES.txt)

"The house replay template scores each entry on the 72-hour forward hourly Solana bars window collected after the deadline and ranks entries by net PnL, highest first. Exact ties go to the earlier submission receipt. A placement reward requires beating the house baseline (`bars/baselines/buy-and-hold`): that score alone where make.fun's automation finalizes the bounty, and where an admin finalizes it, that score with the 90% intervals of its margin over that baseline per asset and per block of time both above 0."

## Type and the three biggest score determinants

Type: forward-window (unseen 72 h after deadline) net-PnL ranking of a
deterministic hourly-bars bot, gated on beating buy-and-hold. The dev
board is a published frozen window; the final window does not exist
yet, so nothing here is tuned to a known final path.

From `competition.yaml` (read twice, with RULES.txt):

1. **Net PnL after costs on $10,000 capital, 7 assets, 1 h bars,
   1-bar latency.** Fee 10 bps + slippage 5 bps per side, plus modelled
   constant-product pool impact that grows with order size. Every
   unnecessary adjustment pays at least 15 bps of its notional; at the
   board's ~330 trades that cost line is where rank is won or lost.
2. **Exposure shape under the caps.** Max weight 2500 bps per asset, no
   shorts, no leverage, max 16 orders/bar, min notional $1. Full
   investment needs at least four assets near the cap; compounding
   means targets must be fractions of current equity, not fixed sizes.
3. **Guardrails and the baseline gate.** At least 8 trades, max
   drawdown ≤ 25%, deterministic across two runs (byte-identical action
   logs), and net PnL strictly above buy-and-hold to be paid. Cash is a
   position: in a falling window, holding less beats holding the
   universe.

## Method

Target-weight controller, hourly. Per asset: shrunk multi-horizon
momentum (2/4/8/16/32 h log returns) damped by path efficiency and a
two-hour exhaustion guard gives expected drift alpha; 24 h return
stdev gives vol. Targets: top-5 positive-alpha assets, weight ∝
exp(0.85 · cross-sectional z) · inverse-vol factor, capped at 24%,
gross 12–92% from breadth and mean alpha (cash is the long-only
hedge when breadth collapses), cut further at 1.5/3/5% drawdown.
Cold start with no history: equal slices like buy-and-hold, then the
controller rotates as bars arrive.

**Cost-aware no-trade band (the one change, per Codex read-only review,
decision: use it).** For each asset, edge_bps = 7 h × |alpha_i −
alpha_portfolio| × 10⁴, where alpha_portfolio is the current holdings'
weighted drift (cash = 0). The order fires only if edge_bps exceeds
15 bps/side + an uncertainty margin (5 + 600·vol bps) — and then its
size is scaled by the surplus ratio and shrunk until modelled pool
impact (`state.impact_bps`) fits inside the surplus. This is not a
fixed delta threshold: the band is wide exactly where the expected
benefit is thin or the estimate is noisy, and vanishes for a decisive
signal. Deploying idle cash clears it easily; swapping between two
similar held assets usually does not — which is the churn that pays
15 bps a side for nothing.

## Board audit (server data only)

Fresh board 2026-12-18 ~14:30 WIB: leader +$3,142.05, 343 trades,
DD 0.321%, 7 assets; cutoff rank 10 +$3,141.10, 328 trades,
DD 0.316%, 7 assets; our e2 rank 23 +$3,066.05, 307 trades,
DD 0.335%, 7 assets, gap −$75.05. e3fresh still in server grading
backlog, not on the board. See AUDIT.md for the accountability number.
Local runs below are validity checks only — not a gap, rank, or score
claim.

## Local checks

- `python3 -m py_compile main.py vendor/makefun_bars.py` — OK.
- Synthetic smoke (empty batch, missing keys, zero close, cold start) —
  no throw, orders well-formed.
- Kit `check --worktree` (no transcripts): 4 passed (competition_open,
  snapshot, license_osi, entrypoint), 1 failed — transcripts_present,
  which is the parent's bundle step; repo_public / repo_owner /
  repo_created_after_open / commit_in_repo / duplicate_snapshot are
  checked at submission, after the parent creates the repo.
- Kit `grade-local`: could not run on this machine — process driver
  needs python3.13 on PATH (only 3.12 here), docker driver needs
  Docker (absent). Kit and dataset verified (43 files, 952 bars
  re-derived) before the sandbox step refused.
- Own end-to-end replay over the kit dev bars (validity only, fills at
  next open less 15 bps, no impact model): runs all 136 bars without
  throwing, 307 trades (guardrail ≥ 8), max drawdown 9.4% (guardrail
  ≤ 25%), 7 assets touched, two runs byte-identical order logs.
