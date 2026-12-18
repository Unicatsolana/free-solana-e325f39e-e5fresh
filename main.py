"""Cost-aware no-trade-band target-weight controller for hourly Solana bars.

Written fresh for u-tidy-panda-57-1115-free-solana-e325f39e (e5fresh).

Idea, in one line: keep a target weight per asset from multi-horizon
momentum, but only pay the 15 bps/side (10 fee + 5 slippage) plus pool
impact when the expected benefit of closing the weight gap, over the
holding horizon, beats that cost plus an uncertainty margin. The band is
therefore not a fixed delta threshold: it widens when an asset's expected
edge over the current portfolio is small or its volatility (estimation
error) is high, and it narrows to nothing for a strong signal. When a
trade does clear the band, its size is also shrunk by the surplus ratio
and by the impact budget, so marginal adjustments stay small and only
decisive ones move the full gap.

Deterministic, standard library only, no clock, no network, no random.
Every guard fails closed to "no orders this bar" instead of throwing.
"""

import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

# --- cost model (competition.yaml: fee_bps 10 + slippage_bps 5) ---
COST_BPS_PER_SIDE = 15.0
HOLD_HOURS = 7.0            # benefit horizon the adjustment must pay for
MARGIN_BASE_BPS = 5.0       # fixed uncertainty margin on top of cost
MARGIN_VOL_BPS = 600.0      # extra margin per unit of hourly volatility

# --- portfolio shape ---
MAX_WEIGHT = 0.24           # under the 2500 bps cap, leaves fill headroom
MAX_GROSS = 0.92            # cash buffer funds buys while sells settle
TOP_N = 5                   # assets that may carry a target weight
MAX_STEP = 0.14             # largest weight change per bar, normal case
MAX_SLIPPAGE_BPS = 450
MIN_TRADE_USD = 8.0         # dust guard on top of the harness minimum

HORIZONS = ((2, 0.30), (4, 0.25), (8, 0.20), (16, 0.15), (32, 0.10))

_history = {}               # symbol -> [log close, ...] in arrival order
_peak_equity = 0


def _clip(x, lo, hi):
    return lo if x < lo else hi if x > hi else x


def _record(batch):
    for bar in batch.get("bars") or []:
        try:
            sym = bar["symbol"]
            close = int(bar["c"])
        except (KeyError, TypeError, ValueError):
            continue
        if close > 0:
            _history.setdefault(sym, []).append(math.log(close))


def _alpha_and_vol(sym):
    """Expected log return per hour (shrunk momentum) and hourly vol."""
    h = _history.get(sym) or []
    if len(h) < 3:
        return None, None
    trend = 0.0
    wsum = 0.0
    for span, w in HORIZONS:
        if len(h) > span:
            trend += w * (h[-1] - h[-1 - span]) / span
            wsum += w
    if wsum == 0.0:
        return None, None
    trend /= wsum

    diffs = [h[i] - h[i - 1] for i in range(max(1, len(h) - 24), len(h))]
    if diffs:
        mean = sum(diffs) / len(diffs)
        var = sum((d - mean) ** 2 for d in diffs) / len(diffs)
        vol = _clip(math.sqrt(var), 0.0015, 0.035)
    else:
        vol = 0.008

    # Efficiency ratio: a clean drift earns more trust than chop of the
    # same net size, so the signal is damped when the path zig-zags.
    span = min(16, len(h) - 1)
    path = sum(abs(h[i] - h[i - 1]) for i in range(len(h) - span, len(h)))
    eff = abs(h[-1] - h[-1 - span]) / path if path > 0 else 0.0
    alpha = 0.42 * trend * (0.55 + 0.45 * _clip(eff, 0.0, 1.0))

    # Exhaustion guard: a two-hour spike far beyond normal vol, with
    # one-bar fill latency, is where momentum entries pay the top.
    if len(h) > 2 and (h[-1] - h[-3]) / 2.0 > 3.0 * vol:
        alpha *= 0.6
    return _clip(alpha, -0.006, 0.006), vol


def _targets(state, alphas, vols):
    """Target weights: relative strength, vol-scaled, capped, gross set
    by breadth and mean trend, cut back as drawdown deepens."""
    ranked = sorted(alphas, key=lambda s: alphas[s], reverse=True)
    chosen = [s for s in ranked if alphas[s] > 0.0][:TOP_N]
    if not chosen:
        chosen = ranked[:2]
    if not chosen:
        return {}

    vals = sorted(alphas.values())
    median = vals[len(vals) // 2]
    spread = math.sqrt(sum((v - median) ** 2 for v in vals) / len(vals)) + 0.0004

    raw = {}
    for sym in chosen:
        z = _clip((alphas[sym] - median) / spread, -1.5, 2.0)
        vol_adj = _clip((0.008 / vols[sym]) ** 0.35, 0.6, 1.5)
        raw[sym] = math.exp(0.85 * z) * vol_adj

    breadth = sum(1 for v in alphas.values() if v > 0.0) / len(alphas)
    mean_alpha = sum(alphas[s] for s in chosen) / len(chosen)
    # Long-only: cash is the hedge. When breadth collapses or even the
    # best assets drift down, gross falls toward a stub instead of
    # riding the universe down with buy-and-hold.
    gross = _clip(0.18 + 0.74 * breadth + _clip(mean_alpha * 40.0, -0.15, 0.05),
                  0.12, MAX_GROSS)
    if mean_alpha <= 0.0:
        gross = min(gross, 0.35)
    if max(alphas.values()) < -0.0005:
        gross = min(gross, 0.12)

    global _peak_equity
    _peak_equity = max(_peak_equity, state.equity)
    if _peak_equity > 0:
        dd = 1.0 - state.equity / _peak_equity
        if dd > 0.05:
            gross *= 0.25
        elif dd > 0.03:
            gross *= 0.40
        elif dd > 0.015:
            gross *= 0.60

    # Waterfill: cap each weight, redistribute the overflow to the rest.
    weights = {s: 0.0 for s in chosen}
    pool = gross
    active = list(chosen)
    while active and pool > 1e-9:
        total_raw = sum(raw[s] for s in active)
        if total_raw <= 0:
            break
        capped = []
        for sym in active:
            share = pool * raw[sym] / total_raw
            if share >= MAX_WEIGHT:
                weights[sym] = MAX_WEIGHT
                pool -= MAX_WEIGHT
                capped.append(sym)
        if not capped:
            for sym in active:
                weights[sym] = pool * raw[sym] / total_raw
            pool = 0.0
        active = [s for s in active if s not in capped]
    return weights


def _sell_qty(state, sym, notional):
    """Quantity worth `notional` quote units at the latest close."""
    held = state.positions.get(sym)
    price = state.close(sym)
    meta = state.symbols.get(sym)
    if held is None or held.qty <= 0 or not price or meta is None:
        return 0
    quote_scale = state.hello["capital"]["quote_scale"]
    qty = (notional * 10 ** (meta["qty_scale"] + meta["price_scale"])
           // (price * 10 ** quote_scale))
    return min(qty, held.qty)


def on_batch(state, batch):
    try:
        return _decide(state, batch)
    except Exception:
        return []  # fail closed: a skipped bar beats a dead bot


def _decide(state, batch):
    _record(batch)
    if state.warming_up or state.equity <= 0:
        return []

    symbols = [s["symbol"] for s in state.hello.get("symbols", [])]
    priced = [s for s in symbols if state.close(s)]
    if not priced:
        return []

    alphas, vols = {}, {}
    for sym in priced:
        alpha, vol = _alpha_and_vol(sym)
        if alpha is not None:
            alphas[sym], vols[sym] = alpha, vol

    cold = len(alphas) < 3
    if cold:
        # No signal yet (no warm-up history): start like buy-and-hold,
        # equal slices, then let the controller rotate as bars arrive.
        targets = {s: MAX_GROSS / len(priced) for s in priced}
    else:
        targets = _targets(state, alphas, vols)
    if not targets and not state.positions:
        return []

    equity = float(state.equity)
    current = {}
    for sym in priced:
        held = state.positions.get(sym)
        current[sym] = (state.value(sym, held.qty) / equity) if held and held.qty else 0.0
    # Portfolio's own expected drift: the yardstick an adjustment must
    # beat. Cash earns 0, so deploying idle cash into a positive-alpha
    # asset clears the band more easily than swapping between two held
    # assets of similar alpha -- exactly the trades worth paying for.
    alpha_bar = sum(current[s] * alphas.get(s, 0.0) for s in priced)

    try:
        min_notional = int(state.hello["fees"]["min_notional_quote_units"])
    except (KeyError, TypeError, ValueError):
        min_notional = 1_000_000
    quote_scale = state.hello["capital"]["quote_scale"]
    dust = max(min_notional, int(MIN_TRADE_USD * 10 ** quote_scale))

    sells, buys = [], []
    for sym in priced:
        delta_w = targets.get(sym, 0.0) - current[sym]
        if abs(delta_w) < 0.004:
            continue
        notional_full = abs(delta_w) * equity

        if cold:
            fraction = 1.0
        else:
            edge_bps = HOLD_HOURS * abs(alphas.get(sym, 0.0) - alpha_bar) * 10_000.0
            margin_bps = MARGIN_BASE_BPS + MARGIN_VOL_BPS * vols.get(sym, 0.008)
            surplus_bps = edge_bps - COST_BPS_PER_SIDE - margin_bps
            if surplus_bps <= 0.0:
                continue  # inside the no-trade band: benefit < cost
            fraction = _clip(surplus_bps / edge_bps, 0.2, 1.0)
            # Impact budget: shrink the order until its modelled pool
            # impact fits inside the surplus (impact is ~linear in size).
            try:
                impact = state.impact_bps(sym, int(notional_full))
            except Exception:
                impact = None
            if impact and impact > surplus_bps:
                fraction *= surplus_bps / impact

        step_cap = MAX_WEIGHT if (cold or alphas.get(sym, 0.0) < -0.0015) else MAX_STEP
        delta_w = _clip(delta_w * fraction, -step_cap, step_cap)
        notional = int(abs(delta_w) * equity)
        if notional < dust:
            continue

        if delta_w < 0:
            qty = _sell_qty(state, sym, notional)
            if qty > 0 and state.value(sym, qty) >= min_notional:
                sells.append({"side": "sell", "symbol": sym, "qty": qty,
                              "max_slippage_bps": MAX_SLIPPAGE_BPS})
        else:
            room = state.weight_room(sym)
            spend = min(notional, room)
            if spend >= dust:
                buys.append({"side": "buy", "symbol": sym,
                             "notional_quote_units": spend,
                             "max_slippage_bps": MAX_SLIPPAGE_BPS})

    # Sell proceeds do not fund buys in the same reply: scale buys to
    # the cash actually on hand, keeping a small reserve for fees.
    budget = int(state.cash * 0.995)
    total_buy = sum(o["notional_quote_units"] for o in buys)
    if total_buy > budget and total_buy > 0:
        scaled = []
        for order in buys:
            spend = order["notional_quote_units"] * budget // total_buy
            if spend >= dust:
                scaled.append({**order, "notional_quote_units": spend})
        buys = scaled

    cap = state.hello.get("caps", {}).get("max_orders_per_bar", 16)
    return (sells + buys)[:cap]


if __name__ == "__main__":
    makefun_bars.run(on_batch)
