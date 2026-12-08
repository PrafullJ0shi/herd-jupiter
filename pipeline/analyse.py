#!/usr/bin/env python3
"""Build docs/data/herd.json from the work files the fetch scripts wrote.

usage: python3 pipeline/analyse.py WORK_DIR
WORK_DIR holds positions.jsonl (every Position account, from getProgramAccounts), live-positions.json
(perps-api /v1/positions for each open wallet), trades.jsonl (perps-api /v1/trades, 30 days) and
fetch-list.json. Market context (pool, prices, candles) is read live when this runs.
"""
from __future__ import annotations
import json, sys, os, time, math, gzip, csv, hashlib, statistics, urllib.request
from collections import defaultdict, Counter
sys.path.insert(0, os.path.dirname(__file__))
import screen as S

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = sys.argv[1] if len(sys.argv) > 1 else "work"
MKTS = ["SOL", "BTC", "ETH"]
MINT = {"So11111111111111111111111111111111111111112": "SOL", "3NZ9JMVBmGAqocybic2c7LQCJScmgsAZ6vQqTDzcqmJh": "BTC",
        "7vfCXTUXx5WJV5JADk17DUJ4ksgau7utNKj4b963voxs": "ETH"}
MINT_OF = {v: k for k, v in MINT.items()}
BINANCE = {"SOL": "SOLUSDT", "BTC": "BTCUSDT", "ETH": "ETHUSDT"}
TIERS = [("under $2k", 0, 2000), ("$2k to $10k", 2000, 10000), ("$10k to $50k", 10000, 50000), ("$50k and up", 50000, 1e18)]


def get(url):
    for i in range(5):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"user-agent": "herd-jupiter/0.1"}), timeout=40))
        except Exception:
            time.sleep(2 * (i + 1))
    raise RuntimeError(url)


def lean(l, s):
    return (l - s) / (l + s) if l + s > 0 else None


def short(a):
    return a[:4] + "..." + a[-4:]


def r2(x, d=2):
    return None if x is None else round(x, d)


def side_book(rows):
    """rows: list of (wallet, side, usd). Counts wallets by net side and sums notional per side."""
    net = defaultdict(float); lu = su = 0.0
    for w, side, usd in rows:
        if side == "long": lu += usd; net[w] += usd
        else: su += usd; net[w] -= usd
    wl = sum(1 for v in net.values() if v > 0); ws = sum(1 for v in net.values() if v < 0)
    return {"wallets": len(net), "wallets_long": wl, "wallets_short": ws, "long_usd": round(lu), "short_usd": round(su),
            "count_lean": r2(lean(wl, ws), 4), "usd_lean": r2(lean(lu, su), 4),
            "long_share_wallets": r2(wl / (wl + ws), 4) if wl + ws else None, "long_share_usd": r2(lu / (lu + su), 4) if lu + su else None}


def main():
    now = int(time.time())
    fl = json.load(open(os.path.join(WORK, "fetch-list.json")))
    pos = [json.loads(l) for l in open(os.path.join(WORK, "positions.jsonl"))]
    gpa_time = int(os.path.getmtime(os.path.join(WORK, "positions.jsonl")))
    live = json.load(open(os.path.join(WORK, "live-positions.json")))
    # ---- universe -------------------------------------------------------------------------
    op = [p for p in pos if p["size"] > 0]
    owners = set(p["owner"] for p in pos)
    last = defaultdict(int); coll = defaultdict(float); mk_open = defaultdict(set)
    for p in pos:
        last[p["owner"]] = max(last[p["owner"]], p["update_time"])
    for p in op:
        coll[p["owner"]] += p["collateral"]; mk_open[p["owner"]].add(p["market"])
    per = {}
    for m in MKTS:
        pm = [p for p in pos if p["market"] == m]; om = [p for p in op if p["market"] == m]
        per[m] = {"wallets_ever": len(set(p["owner"] for p in pm)), "open_wallets": len(set(p["owner"] for p in om)),
                  "long_accounts": sum(p["side"] == "long" for p in om), "short_accounts": sum(p["side"] == "short" for p in om),
                  **side_book([(p["owner"], p["side"], p["size"]) for p in om])}
    act = lambda sec: sum(1 for t in last.values() if t >= gpa_time - sec)
    universe = {"read_at": gpa_time, "position_accounts": len(pos), "wallets_ever": len(owners), "open_accounts": len(op),
                "open_wallets": len(coll), "open_usd": round(sum(p["size"] for p in op)), "open_collateral_usd": round(sum(p["collateral"] for p in op)),
                "active_24h": act(DAY), "active_7d": act(7 * DAY), "active_30d": act(30 * DAY), "markets": per}
    # ghost book: closed accounts by how long ago they were last touched
    bands = [("last 24 hours", DAY), ("1 to 7 days", 7 * DAY), ("7 to 30 days", 30 * DAY), ("30 to 180 days", 180 * DAY), ("180 days to 1 year", 365 * DAY), ("over a year", 1e12)]
    closed = [p for p in pos if p["size"] == 0]
    gb = Counter()
    for p in closed:
        age = gpa_time - p["update_time"]
        for name, lim in bands:
            if age < lim: gb[name] += 1; break
    wb = Counter()
    for w, t in last.items():
        if w in coll: continue
        age = gpa_time - t
        for name, lim in bands:
            if age < lim: wb[name] += 1; break
    ghost = {"closed_accounts": len(closed), "open_accounts": len(op), "closed_by_last_touch": [[n, gb[n]] for n, _ in bands],
             "wallets_nothing_open_by_last_touch": [[n, wb[n]] for n, _ in bands]}
    # concentration of open notional by wallet
    wn = sorted((sum(p["size"] for p in op if False) for _ in []), reverse=True)
    byw = defaultdict(float)
    for p in op: byw[p["owner"]] += p["size"]
    wn = sorted(byw.values(), reverse=True); tot = sum(wn); n = len(wn)
    cum = 0; half = 0
    for i, v in enumerate(wn):
        cum += v
        if cum >= tot / 2: half = i + 1; break
    hhi = sum((v / tot) ** 2 for v in wn)
    conc = {"wallets": n, "top1pct_share": r2(sum(wn[:max(1, n // 100)]) / tot, 4), "top10pct_share": r2(sum(wn[:max(1, n // 10)]) / tot, 4),
            "top10_wallets_share": r2(sum(wn[:10]) / tot, 4), "wallets_for_half": half, "effective_wallets": round(1 / hhi, 1),
            "largest_wallet_share": r2(wn[0] / tot, 4)}
    # size tiers by open collateral, and multi-market wallets
    tiers = []
    for name, lo, hi in TIERS:
        ws = {w for w, c in coll.items() if lo <= c < hi}
        tiers.append({"tier": name, "wallets": len(ws), "markets": {m: side_book([(p["owner"], p["side"], p["size"]) for p in op if p["market"] == m and p["owner"] in ws]) for m in MKTS}})
    multi_ws = {w for w, s in mk_open.items() if len(s) >= 2}
    multi = {"wallets": len(multi_ws), "three_markets": sum(1 for w in multi_ws if len(mk_open[w]) == 3),
             "open_usd": round(sum(byw[w] for w in multi_ws)), "share_of_open_usd": r2(sum(byw[w] for w in multi_ws) / tot, 4),
             "markets": {m: side_book([(p["owner"], p["side"], p["size"]) for p in op if p["market"] == m and p["owner"] in multi_ws]) for m in MKTS}}
    # fresh entries: open accounts whose current position was opened in the last hour / day before the read
    def fresh(sec, ws=None):
        out = {}
        for m in MKTS:
            rows = [(p["owner"], p["side"], p["size"]) for p in op if p["market"] == m and p["open_time"] >= gpa_time - sec and p["size"] >= 100 and (ws is None or p["owner"] in ws)]
            out[m] = side_book(rows)
        return out
    # ---- live positions: liquidation distance ---------------------------------------------
    prices = {m: float(get("https://perps-api.jup.ag/v1/market-stats?mint=" + MINT_OF[m])["price"]) for m in MKTS}
    stats = {m: get("https://perps-api.jup.ag/v1/market-stats?mint=" + MINT_OF[m]) for m in MKTS}
    lp = []
    for w, L in live["positions"].items():
        for p in L:
            m = MINT.get(p.get("marketMint"))
            if not m: continue
            lp.append({"owner": w, "market": m, "side": p["side"], "size": S.f(p["size"]), "collateral": S.f(p["collateral"]),
                       "liq": S.f(p["liquidationPrice"]), "pnlAfterFees": S.f(p.get("pnlAfterFees")) / 1e6, "entry": S.f(p["entryPrice"]), "leverage": S.f(p.get("leverage"))})
    for p in lp:
        pr = prices[p["market"]]
        p["distance"] = ((pr - p["liq"]) / pr if p["side"] == "long" else (p["liq"] - pr) / pr) if p["liq"] > 0 else None
    DB = [("past or under 2%", -1e9, 0.02), ("2 to 5%", 0.02, 0.05), ("5 to 10%", 0.05, 0.10), ("10 to 20%", 0.10, 0.20), ("20% or more", 0.20, 1e9)]
    def cascade(rows):
        out = {}
        for m in MKTS:
            o = {}
            for side in ("long", "short"):
                rs = [p for p in rows if p["market"] == m and p["side"] == side and p["distance"] is not None]
                o[side] = {"usd": round(sum(p["size"] for p in rs)), "bands": [[b, round(sum(p["size"] for p in rs if lo <= p["distance"] < hi)), sum(1 for p in rs if lo <= p["distance"] < hi)] for b, lo, hi in DB],
                           "within5_usd": round(sum(p["size"] for p in rs if p["distance"] < 0.05)), "within10_usd": round(sum(p["size"] for p in rs if p["distance"] < 0.10))}
            l5, s5 = o["long"]["within5_usd"], o["short"]["within5_usd"]
            o["closer"] = "neither" if l5 == s5 else ("long" if l5 > s5 else "short")
            o["move_5pct_down_liquidates_usd"] = l5; o["move_5pct_up_liquidates_usd"] = s5
            out[m] = o
        return out
    # ---- funnel ------------------------------------------------------------------------------
    trades = {}; trunc = set(); errs = set()
    for l in open(os.path.join(WORK, "trades.jsonl")):
        d = json.loads(l); trades[d["w"]] = d["t"]
        if d["err"] and d["err"].startswith("trunc"): trunc.add(d["w"])
        elif d["err"]: errs.add(d["w"])
    tnow = fl["window_end"]
    openset = set(fl["open"])
    livepos = defaultdict(list)
    for p in lp: livepos[p["owner"]].append(p)
    res = {}
    for w, ts in trades.items():
        if w in errs: continue
        for t in ts: t["market"] = MINT.get(t["mint"], "?")
        res[w] = S.judge(ts, livepos.get(w, []), tnow, 30, w in trunc)
    def fstage(ws):
        rs = [res[w] for w in ws if w in res]
        c = Counter(r["reason"].split(",")[0] if r["stage"] == "C" and r["reason"] else r["reason"] for r in rs if r["stage"] == "C")
        return {"read": len(rs), "fail_A_size": sum(r["stage"] == "A" for r in rs), "fail_B_profit": sum(r["stage"] == "B" for r in rs),
                "reached_C": sum(r["stage"] in ("C", "herd") for r in rs), "fail_C": sum(r["stage"] == "C" for r in rs), "fail_C_reasons": c.most_common(),
                "strict": sum(r.get("status") == "strict" for r in rs), "probable": sum(r.get("status") == "probable" for r in rs)}
    funnel = {"window_start": fl["window_start"], "window_end": tnow, "ingested": len(owners), "open_now": len(coll),
              "active_30d": universe["active_30d"], "queued": len(fl["open"]) + len(fl["active_closed"]), "trade_read_errors": len(errs),
              "open_wallets": fstage(openset), "all_read": fstage(res.keys())}
    herd = {w for w, r in res.items() if r["stage"] == "herd"}
    persistent = {w for w in herd if res[w]["persistent"]}
    # ---- market context ----------------------------------------------------------------------
    jlp = get("https://perps-api.jup.ag/v1/jlp-info")
    pool = {}
    for c in jlp["custodies"]:
        m = {"WBTC": "BTC"}.get(c["symbol"], c["symbol"])
        if m in MKTS:
            pool[m] = {"guaranteed_usd": round(int(c["guaranteedUsd"]) / 1e6), "global_short_usd": round(int(c["globalShortSizes"]) / 1e6), "utilization_pct": c["utilizationPct"]}
    pools = {m: get("https://perps-api.jup.ag/v1/pool-info?mint=" + MINT_OF[m]) for m in MKTS}
    candles = {m: get(f"https://data-api.binance.vision/api/v3/klines?symbol={BINANCE[m]}&interval=1h&limit=200") for m in MKTS}
    # liquidations in the last 24 h among wallets whose trades were read
    liq24 = {m: {"long": [0, 0.0], "short": [0, 0.0]} for m in MKTS}
    for w, ts in trades.items():
        for t in ts:
            if t.get("orderType") == "Liquidation" and t["createdTime"] >= tnow - DAY and t["market"] in MKTS:
                x = liq24[t["market"]][t["side"]]; x[0] += 1; x[1] += S.f(t["size"])
    # capitulation waves (Capitulation Clock port): >= 3 herd wallets close at a loss in one market within 30 min
    waves = []
    for m in MKTS:
        ev = sorted((t["createdTime"], w) for w in herd for t in trades[w] if t["market"] == m and t["action"] == "Decrease" and S.f(t["pnl"]) - S.f(t["fee"]) < 0 and t["createdTime"] >= tnow - 30 * DAY)
        i = 0
        while i < len(ev):
            j = i; ws = set()
            while j < len(ev) and ev[j][0] - ev[i][0] <= 1800: ws.add(ev[j][1]); j += 1
            if len(ws) >= 3:
                waves.append({"market": m, "start": ev[i][0], "wallets": len(ws)}); i = j
            else: i += 1
    # ---- meter ----------------------------------------------------------------------------------
    def clip(x): return max(-1.0, min(1.0, x))
    meter = {}
    herd_open = {m: side_book([(p["owner"], p["side"], p["size"]) for p in op if p["market"] == m and p["owner"] in herd]) for m in MKTS}
    pers_open = {m: side_book([(p["owner"], p["side"], p["size"]) for p in op if p["market"] == m and p["owner"] in persistent]) for m in MKTS}
    fresh60, fresh24 = fresh(3600), fresh(DAY); fresh24h_herd = fresh(DAY, herd)
    casc_all = cascade(lp)
    for m in MKTS:
        k = candles[m]; cl = [float(x[4]) for x in k]; hi = [float(x[2]) for x in k]; lo = [float(x[3]) for x in k]
        rets = [math.log(b / a) for a, b in zip(cl, cl[1:])]
        sig7 = statistics.pstdev(rets[-168:]); sig1 = statistics.pstdev(rets[-24:])
        tr_ = [max(h - l, abs(h - c0), abs(l - c0)) for h, l, c0 in zip(hi[1:], lo[1:], cl[:-1])]
        atr = sum(tr_[:14]) / 14
        for x in tr_[14:]: atr = (atr * 13 + x) / 14
        r1 = math.log(cl[-1] / cl[-2]); r4 = math.log(cl[-1] / cl[-5]); r24 = math.log(cl[-1] / cl[-25])
        hb, pb = herd_open[m], pers_open[m]; ab = per[m]; t50 = tiers[3]["markets"][m]; mm = multi["markets"][m]
        enough = hb["wallets"] >= 8
        l24 = liq24[m]; ca = casc_all[m]
        inputs = [
            ("Herd wallets by count", hb["count_lean"] if enough else None, f'{hb["wallets_long"]} long / {hb["wallets_short"]} short of {hb["wallets"]} screened traders holding {m}'),
            ("Herd wallets by size", hb["usd_lean"] if enough else None, f'${hb["long_usd"]:,} long vs ${hb["short_usd"]:,} short'),
            ("Persistent traders", pb["count_lean"] if pb["wallets"] >= 5 else None, f'{pb["wallets_long"]} long / {pb["wallets_short"]} short of {pb["wallets"]} (up in both halves of the 30 days)'),
            ("Every open wallet by count", ab["count_lean"], f'{ab["wallets_long"]:,} long / {ab["wallets_short"]:,} short of {ab["wallets"]:,} open wallets'),
            ("Every open wallet by size", ab["usd_lean"], f'${ab["long_usd"]:,} long vs ${ab["short_usd"]:,} short'),
            ("$50k+ collateral wallets", t50["usd_lean"] if t50["wallets"] >= 5 else None, f'{t50["wallets_long"]} long / {t50["wallets_short"]} short, ${t50["long_usd"]:,} vs ${t50["short_usd"]:,}'),
            ("Wallets open in 2+ markets", mm["usd_lean"] if mm["wallets"] >= 5 else None, f'{mm["wallets_long"]} long / {mm["wallets_short"]} short, ${mm["long_usd"]:,} vs ${mm["short_usd"]:,}'),
            ("Fresh entries, last 60 min", fresh60[m]["usd_lean"] if fresh60[m]["wallets"] >= 3 else None, f'{fresh60[m]["wallets_long"]} long / {fresh60[m]["wallets_short"]} short opened, ${fresh60[m]["long_usd"]:,} vs ${fresh60[m]["short_usd"]:,}'),
            ("Herd fresh entries, last 24 h", fresh24h_herd[m]["usd_lean"] if fresh24h_herd[m]["wallets"] >= 3 else None, f'{fresh24h_herd[m]["wallets_long"]} long / {fresh24h_herd[m]["wallets_short"]} short, ${fresh24h_herd[m]["long_usd"]:,} vs ${fresh24h_herd[m]["short_usd"]:,}'),
            ("Liquidations, last 24 h", lean(l24["short"][1], l24["long"][1]) if l24["short"][0] + l24["long"][0] >= 3 else None, f'{l24["long"][0]} longs (${l24["long"][1]:,.0f}) and {l24["short"][0]} shorts (${l24["short"][1]:,.0f}) liquidated; more shorts liquidated points up'),
            ("Notional within 5% of liquidation", lean(ca["short"]["within5_usd"], ca["long"]["within5_usd"]) if ca["short"]["within5_usd"] + ca["long"]["within5_usd"] > 0 else None, f'${ca["long"]["within5_usd"]:,} of longs and ${ca["short"]["within5_usd"]:,} of shorts; more shorts close to liquidation points up'),
            ("Trend, 1 h", clip(r1 / (2 * sig7)), f'{r1 * 100:+.2f}% (Binance 1h close)'),
            ("Trend, 4 h", clip(r4 / (2 * sig7 * 2)), f'{r4 * 100:+.2f}%'),
            ("Trend, 24 h", clip(r24 / (2 * sig7 * math.sqrt(24))), f'{r24 * 100:+.2f}%'),
        ]
        have = [v for _, v, _ in inputs if v is not None]
        raw = 100 * sum(have) / len(have) if have else 0.0
        highvol = sig1 > 1.5 * sig7
        score = raw * (0.75 if highvol else 1.0)
        label = "BUY" if score >= 30 else "SELL" if score <= -30 else "WAIT"
        price = prices[m]; R = 3 * atr
        plan = None
        if label != "WAIT":
            d = 1 if label == "BUY" else -1
            plan = {"entry": round(price, 4), "stop": round(price - d * R, 4), "tp1": round(price + d * 2 * R, 4), "tp2": round(price + d * 4 * R, 4), "time_stop_h": 48, "atr_1h": round(atr, 4)}
        strongest = max(((n, v, d) for n, v, d in inputs if v is not None), key=lambda x: abs(x[1]), default=None)
        meter[m] = {"label": label, "score": round(score, 1), "raw": round(raw, 1), "inputs_with_data": len(have), "inputs_total": len(inputs),
                    "high_vol": highvol, "sigma_1h_24h": round(sig1, 5), "sigma_1h_7d": round(sig7, 5), "atr_1h": round(atr, 4), "price": price,
                    "strongest": {"name": strongest[0], "value": round(strongest[1], 3), "detail": strongest[2]} if strongest else None,
                    "inputs": [{"name": n, "value": None if v is None else round(v, 3), "detail": d} for n, v, d in inputs], "plan": plan,
                    "crowding": {"score": None if hb["usd_lean"] is None else round(abs(hb["usd_lean"]) * 100), "all_open_score": None if ab["usd_lean"] is None else round(abs(ab["usd_lean"]) * 100)}}
    # ---- leaderboard -----------------------------------------------------------------------------
    board = []
    for w in herd:
        r = res[w]; L = [p for p in op if p["owner"] == w]
        board.append({"wallet": short(w), "status": r["status"], "quality": r["quality"], "net_30d": r["realised_net"], "open_pnl": r["open_pnl"],
                      "round_trips": r["round_trips"], "active_days": r["active_days"], "median_hold_min": r["median_hold_min"], "persistent": r["persistent"],
                      "open": ", ".join(sorted(f'{p["side"]} {p["market"]} ${p["size"]:,.0f}' for p in L)) or "nothing open"})
    board.sort(key=lambda x: -x["quality"])
    fb = None
    fp = os.path.join(WORK, "fresh-new.json")
    if os.path.exists(fp):
        x = json.load(open(fp)); nw = set(x["new"])
        fb = {"read_at": x["gpa_time"], "active_24h": x["active_24h"], "touched_only_in_24h": x["candidates"], "new_wallets": x["new_wallets"], "unknown": x["unknown"],
              "returning": x["active_24h"] - x["new_wallets"] - x["unknown"], "new_open_now": sum(1 for w in nw if w in coll),
              "new_open_usd": round(sum(byw[w] for w in nw)), "new_markets": {m: side_book([(p["owner"], p["side"], p["size"]) for p in op if p["market"] == m and p["owner"] in nw]) for m in MKTS}}
    dp = os.path.join(WORK, "drift-universe.json")
    drift = json.load(open(dp)) if os.path.exists(dp) else None
    out = {"built_at": now, "fresh_blood": fb, "drift": drift, "label": "paper / untested, not advice", "universe": universe, "ghost": ghost, "concentration": conc,
           "tiers": tiers, "multi_market": multi, "fresh_60min": fresh60, "fresh_24h": fresh24, "herd_open": herd_open, "persistent_open": pers_open,
           "cascade_all_open": casc_all, "cascade_herd": cascade([p for p in lp if p["owner"] in herd]), "pool": pool,
           "pool_info": {m: {k: pools[m].get(k) for k in ("longUtilizationPercent", "shortUtilizationPercent", "longBorrowRatePercent", "shortBorrowRatePercent", "openFeePercent")} for m in MKTS},
           "prices": prices, "price_change_24h": {m: stats[m].get("priceChange24H") for m in MKTS}, "live_positions": {"read_at": live["readAt"], "wallets": live["wallets"], "failed": len(live["failed"]), "positions": len(lp)},
           "funnel": funnel, "herd_size": {"strict": sum(res[w]["status"] == "strict" for w in herd), "probable": sum(res[w]["status"] == "probable" for w in herd), "persistent": len(persistent),
           "with_open_positions": sum(1 for w in herd if w in coll)}, "liquidations_24h": liq24, "capitulation_waves": {"count": len(waves), "latest": sorted(waves, key=lambda x: -x["start"])[:8]},
           "meter": meter, "leaderboard": board[:30]}
    os.makedirs(os.path.join(ROOT, "docs", "data"), exist_ok=True)
    json.dump(out, open(os.path.join(ROOT, "docs", "data", "herd.json"), "w"), indent=1)
    # history and the hash-locked call ledger
    hp = os.path.join(ROOT, "docs", "data", "history.json")
    hist = json.load(open(hp)) if os.path.exists(hp) else []
    hist.append({"t": now, **{m: {"label": meter[m]["label"], "score": meter[m]["score"], "herd_long_share_wallets": herd_open[m]["long_share_wallets"],
                                  "open_long_share_usd": per[m]["long_share_usd"], "price": prices[m]} for m in MKTS}})
    json.dump(hist, open(hp, "w"), indent=1)
    cp = os.path.join(ROOT, "docs", "data", "calls.json")
    calls = json.load(open(cp)) if os.path.exists(cp) else []
    for m in MKTS:
        if meter[m]["plan"]:
            c = {"market": m, "side": meter[m]["label"], "made_at": now, **meter[m]["plan"]}
            c["sha256"] = hashlib.sha256(json.dumps(c, sort_keys=True).encode()).hexdigest()
            calls.append(c)
    json.dump(calls, open(cp, "w"), indent=1)
    # per-wallet screen results, public addresses only
    with gzip.open(os.path.join(ROOT, "data", "funnel-wallets.csv.gz"), "wt", newline="") as f:
        cw = csv.writer(f); keys = ["stage", "status", "reason", "equity", "gain", "realised_net", "open_pnl", "volume", "fills", "round_trips", "median_hold_min", "active_days", "quality", "human_prob", "persistent", "liquidations"]
        cw.writerow(["wallet"] + keys)
        for w, r in sorted(res.items()):
            cw.writerow([w] + [r.get(k) for k in keys])
    print(json.dumps({"universe": {k: universe[k] for k in ("wallets_ever", "open_wallets", "open_usd", "active_30d")}, "funnel": funnel, "herd": out["herd_size"],
                      "meter": {m: (meter[m]["label"], meter[m]["score"], meter[m]["inputs_with_data"]) for m in MKTS}}, indent=1))


DAY = 86400
if __name__ == "__main__":
    main()
