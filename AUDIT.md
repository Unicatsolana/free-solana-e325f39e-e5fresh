# AUDIT — e5fresh accountability (server board numbers only)

Board, 2026-12-18 ~14:30 WIB (server data, the only gap source):

- Leader: +$3,142.05, 343 trades, DD 0.321%, 7 assets.
- Cutoff, rank 10 (last paid): +$3,141.10, 328 trades, DD 0.316%, 7 assets.
- Ours, e2, rank 23: +$3,066.05, 307 trades, DD 0.335%, 7 assets.
- Gap to cutoff: −$75.05. e3fresh: still preparing in the server
  grading backlog since morning, not yet on the board — unproven.

## What this version must do

- Net PnL more than **+$75.05 above our e2 board number** after all
  costs, i.e. above +$3,141.10 on the same board — and that is a floor,
  not a target: the cutoff rises near the deadline, so a thin margin
  over rank 10 is not safety. The aim is well above the cutoff.
- Trades and drawdown alone prove nothing. Fewer, cheaper trades only
  count if the net number moves; DD must stay in the cutoff's class
  (~0.3% on this board) rather than buying PnL with drawdown the
  leaders do not take.
- The mechanism accountable for the gap is the cost-aware no-trade
  band: adjustments whose seven-hour expected benefit does not beat
  15 bps/side + pool impact + uncertainty margin are not sent. If the
  board number does not move past the cutoff, this mechanism failed on
  its own terms and the next iteration attacks the next source of gap,
  not a smaller threshold tweak.
- No local number is a claim. Grade-local/check output is a validity
  check (determinism, guardrails, protocol), never a predicted rank.
  Until this version appears on the server board, its status is
  unproven.
