"""Herd of Top Traders' wallet screen, ported to Jupiter Perps trade events. Pure functions, no I/O.

Inputs per wallet are Jupiter Perps trade events (Increase / Decrease, including liquidations) as
returned by the public perps-api /v1/trades index of on-chain events, plus the wallet's open
positions. Thresholds are Herd's (app/quality.py, research/audit/model.py), with the Jupiter
changes listed in docs/METHOD.md: at least 5 round trips and 5 active days for the strict test, no
fills-per-day maker test beyond Herd's hard 1,000 a day, and no deposit/withdrawal test (Jupiter
collateral moves with each trade, so there is no account balance to compare flows against).
"""
from __future__ import annotations
import math, statistics
from collections import Counter, defaultdict

HOUR, DAY = 3600, 86400
REAL_MIN_EQUITY = 2000.0
WASH_TURNOVER, WASH_EDGE = 30.0, 0.0001
MM_HOLD_MIN, MM_MIN_TRIPS = 10.0, 10
HARD_FPD = 1000.0
HEDGE_LO, HEDGE_HI, HEDGE_NET = 0.5, 2.0, 0.15
MIN_TRIPS, MIN_DAYS = 5, 5
TOP_HOUR_MAX = 0.50
HUMAN_FPD = 100.0
HUMAN_MIN_FILLS, QUIET_SHARE = 40, 0.02
SLEEP_H, GAP_CV, SIZE_REPEAT = 4, 0.9, 0.35
HUMAN_MIN, QUALITY_MIN = 0.60, 0.25
Q_MIN_BUCKETS, Q_MIN_DAYS = 3, 3
SCHED_ENTROPY, SCHED_TOP_HOUR, SCHED_MIN_DAYS = 0.15, 0.70, 5


def f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return 0.0


def round_trips(trades):
    """Rebuild round trips per position account. Returns (trips, holds_minutes).
    A trip closes when a Decrease brings the tracked size to (near) zero. Positions already open
    before the window have no known open time and are left out of hold times."""
    by = defaultdict(list)
    for t in trades:
        by[t["positionPubkey"]].append(t)
    trips, holds = 0, []
    for ts in by.values():
        ts.sort(key=lambda t: t["createdTime"])
        size, opened, peak, known = 0.0, None, 0.0, False
        for t in ts:
            s = f(t["size"])
            if t["action"] == "Increase":
                if size <= 1e-6:
                    opened, peak, known = t["createdTime"], 0.0, True
                size += s; peak = max(peak, size)
            else:
                size -= s
                if size <= max(1.0, 0.01 * peak) or t.get("orderType") == "Liquidation":
                    trips += 1
                    if known and opened is not None:
                        holds.append((t["createdTime"] - opened) / 60.0)
                    size, opened, known, peak = 0.0, None, False, 0.0
    return trips, holds


def window_stats(events, span_days):
    """Herd's window_stats on (time, net PnL) events: closed PnL minus fees per trade."""
    n = len(events)
    out = {"n_fills": n, "fills_per_day": n / span_days, "total": sum(v for _, v in events)}
    if not n:
        out.update(buckets=0, top_share=None, active_days=0, pos_day_share=None, sharpe=None, pf=None, total_gain=0.0)
        return out
    hs, ds = defaultdict(float), defaultdict(float)
    for t, v in events:
        hs[t // HOUR] += v; ds[t // DAY] += v
    nz = [v for v in hs.values() if abs(v) > 1e-9]
    gp = sum(v for v in nz if v > 0); gl = -sum(v for v in nz if v < 0)
    dv = list(ds.values()); act = [v for v in dv if abs(v) > 1e-9]
    sd = statistics.pstdev(dv) if len(dv) > 1 else 0.0
    out.update(buckets=len(nz), top_share=(max(nz) / gp if gp > 0 else None), active_days=len(act),
               pos_day_share=(sum(1 for v in act if v > 0) / max(1, len(act))),
               sharpe=(statistics.mean(dv) / sd if sd > 0 else None), pf=(gp / gl if gl > 0 else None), total_gain=gp)
    return out


def human_stats(times, keys):
    n = len(times)
    out = {"n": n, "enough": n >= HUMAN_MIN_FILLS}
    if not out["enough"]:
        return out
    hist = [0] * 24
    for t in times:
        hist[(t // HOUR) % 24] += 1
    p = [h / n for h in hist]
    nz = [x for x in p if x > 0]
    out["hour_entropy"] = -sum(x * math.log(x) for x in nz) / math.log(24)
    out["top_hour_share"] = max(p)
    best = run = 0
    for k in range(48):
        run = run + 1 if p[k % 24] < QUIET_SHARE else 0
        best = max(best, min(run, 24))
    out["sleep_run_h"] = best
    ut = sorted(set(times)); gaps = [b - a for a, b in zip(ut, ut[1:])]
    m = statistics.mean(gaps) if gaps else 0
    out["gap_cv"] = statistics.pstdev(gaps) / m if len(gaps) >= 30 and m > 0 else None
    out["size_repeat"] = Counter(keys).most_common(1)[0][1] / n
    return out


def composite(s):
    sh = min(max(s["sharpe"] or 0.0, 0.0), 3.0) / 3.0
    pf = min(s["pf"] or 0.0, 5.0) / 5.0
    return 0.4 * sh + 0.3 * (s["pos_day_share"] or 0.0) + 0.2 * pf + 0.1 * min(s["buckets"], 50) / 50.0


def quality(s):
    if s["total"] <= 0 or s["buckets"] < Q_MIN_BUCKETS or s["active_days"] < Q_MIN_DAYS:
        return 0.0
    cred = math.sqrt(min(1.0, s["buckets"] / 12)) * math.sqrt(min(1.0, s["active_days"] / 7))
    top = s["top_share"]; conc = 1.0 if top is None or top <= 0.5 else max(0.3, 1.0 - (top - 0.5) * 1.4)
    return round(composite(s) * cred * conc, 4)


def human_prob(s, h):
    fpd = s["fills_per_day"]; t = {}
    t["fills_per_day"] = 1.0 if fpd <= 20 else 0.4 if fpd <= 60 else -0.3 if fpd <= 150 else -0.9 if fpd <= 400 else -1.6
    if h.get("enough"):
        sl = h.get("sleep_run_h", 0)
        t["sleep"] = 0.8 if sl >= 4 else (0.0 if sl >= 2 else -0.5)
        cv = h.get("gap_cv"); t["timing"] = 0.0 if cv is None else (0.6 if cv >= 0.9 else -0.7)
        sr = h.get("size_repeat", 0); t["sizes"] = 0.5 if sr <= 0.35 else (-0.3 if sr <= 0.5 else -1.2)
    else:
        t["few_fills"] = 0.5
    return 1 / (1 + math.exp(-sum(t.values())))


def hedged(open_positions):
    """Opposite legs in one market with a notional ratio of 0.5 to 2, or a book that is
    delta-neutral (net / gross under 0.15) across two or more legs."""
    by = defaultdict(lambda: [0.0, 0.0]); net = gross = 0.0
    for p in open_positions:
        s = f(p["size"]); i = 0 if p["side"] == "long" else 1
        by[p["market"]][i] += s; gross += s; net += s if i == 0 else -s
    for l, sh in by.values():
        if l > 0 and sh > 0 and HEDGE_LO <= l / sh <= HEDGE_HI:
            return True
    return len(open_positions) >= 2 and gross > 0 and abs(net) / gross < HEDGE_NET


def judge(trades, open_positions, now, span_days=30, truncated=False):
    """Run the funnel for one wallet. Returns a dict with the stage reached and every statistic."""
    t0 = now - span_days * DAY
    tr = [t for t in trades if t0 <= t["createdTime"] <= now]
    ev = [(t["createdTime"], f(t["pnl"]) - f(t["fee"])) for t in tr]
    s = window_stats(ev, span_days)
    open_coll = sum(f(p["collateral"]) for p in open_positions)
    open_pnl = sum(f(p["pnlAfterFees"]) for p in open_positions)
    posted = max([-f(t["collateralUsdDelta"]) for t in tr if t["action"] == "Increase"] + [0.0])
    equity = open_coll + open_pnl if open_positions else posted
    volume = sum(f(t["size"]) for t in tr)
    trips, holds = round_trips(tr)
    h = human_stats([t["createdTime"] for t in tr], [t["mint"] + "|" + str(t["size"]) for t in tr])
    gain = s["total"] + open_pnl
    half = now - span_days * DAY / 2
    first = sum(v for t, v in ev if t < half); second = sum(v for t, v in ev if t >= half)
    r = {"fills": s["n_fills"], "fills_per_day": round(s["fills_per_day"], 2), "realised_net": round(s["total"], 2),
         "open_pnl": round(open_pnl, 2), "gain": round(gain, 2), "equity": round(equity, 2), "volume": round(volume, 2),
         "round_trips": trips, "median_hold_min": round(statistics.median(holds), 1) if holds else None,
         "active_days": s["active_days"], "buckets": s["buckets"], "top_share": s["top_share"],
         "pos_day_share": s["pos_day_share"], "sharpe": s["sharpe"], "pf": s["pf"],
         "liquidations": sum(1 for t in tr if t.get("orderType") == "Liquidation"),
         "persistent": first > 0 and second > 0, "human": {k: v for k, v in h.items() if k != "n"}}
    r["quality"] = quality(s); r["human_prob"] = round(human_prob(s, h), 3)

    def out(stage, reason=None, status=None):
        r.update(stage=stage, reason=reason, status=status); return r
    if equity < REAL_MIN_EQUITY:
        return out("A", "A_small")
    if gain <= 0:
        return out("B", "B_not_profitable")
    if truncated or s["fills_per_day"] > HARD_FPD:
        return out("C", "mm_fill_rate")
    if equity > 0 and volume > WASH_TURNOVER * equity and abs(s["total"]) / max(volume, 1) < WASH_EDGE:
        return out("C", "wash")
    if len(holds) >= MM_MIN_TRIPS and statistics.median(holds) < MM_HOLD_MIN:
        return out("C", "mm_short_holds")
    if hedged(open_positions):
        return out("C", "hedger")
    if h.get("enough") and s["active_days"] >= SCHED_MIN_DAYS and (h["hour_entropy"] <= SCHED_ENTROPY or h["top_hour_share"] > SCHED_TOP_HOUR):
        return out("C", "scheduled_bot")
    fails = []
    if trips < MIN_TRIPS: fails.append("few_round_trips")
    if s["active_days"] < MIN_DAYS: fails.append("few_active_days")
    if s["top_share"] is not None and s["top_share"] > TOP_HOUR_MAX: fails.append("one_big_hour")
    if s["fills_per_day"] > HUMAN_FPD: fails.append("fill_rate")
    if h.get("enough"):
        if h["sleep_run_h"] < SLEEP_H: fails.append("no_quiet_stretch")
        if h["gap_cv"] is not None and h["gap_cv"] < GAP_CV: fails.append("regular_timing")
        if h["size_repeat"] > SIZE_REPEAT: fails.append("repeated_sizes")
    if not fails:
        return out("herd", None, "strict")
    if r["human_prob"] >= HUMAN_MIN and r["quality"] >= QUALITY_MIN and s["total"] > 0:
        return out("herd", ",".join(fails), "probable")
    return out("C", ",".join(fails))
