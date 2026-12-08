#!/usr/bin/env python3
"""Decode drift/user-XX.json into Drift universe counts (drift-universe.json) and per-wallet rows."""
import json, glob, base64, struct, collections, gzip, csv, sys, os, urllib.request
A = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
def b58(x):
    n = int.from_bytes(x, "big"); s = ""
    while n: n, r = divmod(n, 58); s = A[r] + s
    return "1" * (len(x) - len(x.lstrip(b"\0"))) + s
MK = {0: "SOL", 1: "BTC", 2: "ETH"}
prices = {m: float(json.load(urllib.request.urlopen(f"https://data-api.binance.vision/api/v3/ticker/price?symbol={m}USDT"))["price"]) for m in MK.values()}
auth, stats, pos = {}, {}, []
files = sorted(glob.glob("drift/user-*.json"))
for f in files:
    d = json.load(open(f))
    for pk, x in d["auth"]: auth[pk] = b58(base64.b64decode(x))
    for pk, x in d["stats"]:
        b = base64.b64decode(x)
        dep, wd, _, spnl = struct.unpack_from("<QQQq", b, 0); slot = struct.unpack_from("<Q", b, 56)[0]; idle = b[78]
        stats[pk] = (dep / 1e6, wd / 1e6, spnl / 1e6, slot, idle)
    for pk, x in d["perp"]:
        b = base64.b64decode(x)
        for i in range(8):
            o = i * 96
            base, quote = struct.unpack_from("<qq", b, o + 8); qentry = struct.unpack_from("<q", b, o + 32)[0]; mi = struct.unpack_from("<H", b, o + 92)[0]
            if base != 0: pos.append((pk, mi, base / 1e9, qentry / 1e6))
wal = set(auth.values()); openw = collections.defaultdict(lambda: collections.defaultdict(lambda: [0.0, 0.0]))
other_markets = collections.Counter()
for pk, mi, base, qe in pos:
    m = MK.get(mi)
    if not m: other_markets[mi] += 1; continue
    w = auth.get(pk)
    openw[m][w][0 if base > 0 else 1] += abs(base) * prices[m]
maxslot = max(s[3] for s in stats.values())
out = {"slices_read": len(files), "user_accounts": len(auth), "wallets_ever": len(wal), "non_idle_accounts_read": sum(1 for f in files for _ in json.load(open(f))["perp"]),
       "open_perp_positions": len(pos), "open_positions_other_markets": sum(other_markets.values()),
       "wallets_with_open_perp": len({auth.get(pk) for pk, *_ in pos}), "prices_binance": prices, "markets": {}}
for m in MK.values():
    ws = openw[m]; L = sum(1 for v in ws.values() if v[0] > v[1]); S = sum(1 for v in ws.values() if v[1] > v[0])
    lu = sum(v[0] for v in ws.values()); su = sum(v[1] for v in ws.values())
    out["markets"][m] = {"open_wallets": len(ws), "wallets_long": L, "wallets_short": S, "long_usd": round(lu), "short_usd": round(su), "long_share_usd": round(lu / (lu + su), 4) if lu + su else None}
both = wal & set(l.split(",")[0] for l in gzip.open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "jupiter-perps-wallets.csv.gz"), "rt")) if "--overlap" in sys.argv else None
if both is not None: out["wallets_also_on_jupiter"] = len(both)
json.dump(out, open("drift-universe.json", "w"), indent=1)
print(json.dumps(out, indent=1))
