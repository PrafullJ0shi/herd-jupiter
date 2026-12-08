#!/usr/bin/env python3
"""Decode raw/gpa-XX.json (Jupiter Perps Position accounts) into positions.jsonl and wallets.json."""
import json, glob, base64, struct, urllib.request, collections, sys, time
A = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
def b58(x):
    n = int.from_bytes(x, "big"); s = ""
    while n: n, r = divmod(n, 58); s = A[r] + s
    return "1" * (len(x) - len(x.lstrip(b"\0"))) + s
def b58d(s):
    n = 0
    for c in s: n = n * 58 + A.index(c)
    b = n.to_bytes(32, "big") if n else b"\0" * 32
    return b
P = 2**255 - 19; D = (-121665 * pow(121666, P - 2, P)) % P
def on_curve(b):
    y = int.from_bytes(b, "little") & ((1 << 255) - 1)
    if y >= P: return False
    u = (y * y - 1) % P; v = (D * y * y + 1) % P
    x2 = u * pow(v, P - 2, P) % P
    return x2 == 0 or pow(x2, (P - 1) // 2, P) == 1
def rpc(m, p):
    req = urllib.request.Request("https://api.mainnet-beta.solana.com", json.dumps({"jsonrpc": "2.0", "id": 1, "method": m, "params": p}).encode(), {"content-type": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=60))
pos = []
for f in sorted(glob.glob("raw/gpa-*.json")):
    for pk, d in json.load(open(f))["accounts"]:
        b = base64.b64decode(d)
        owner = b58(b[8:40]); custody = b58(b[72:104]); coll = b58(b[104:136])
        ot, ut, side = struct.unpack_from("<qqB", b, 136)
        price, size, collu, rpnl = struct.unpack_from("<QQQq", b, 153)
        pos.append(dict(pk=pk, owner=owner, custody=custody, coll=coll, open_time=ot, update_time=ut,
                        side={1: "long", 2: "short"}.get(side, "?"), entry=price / 1e6, size=size / 1e6, collateral=collu / 1e6, realised=rpnl / 1e6))
cust = sorted({p["custody"] for p in pos} | {p["coll"] for p in pos})
info = rpc("getMultipleAccounts", [cust, {"encoding": "base64", "dataSlice": {"offset": 0, "length": 72}}])["result"]["value"]
mint_of = {c: b58(base64.b64decode(i["data"][0])[40:72]) for c, i in zip(cust, info) if i}
MINT = {"So11111111111111111111111111111111111111112": "SOL", "3NZ9JMVBmGAqocybic2c7LQCJScmgsAZ6vQqTDzcqmJh": "BTC",
        "7vfCXTUXx5WJV5JADk17DUJ4ksgau7utNKj4b963voxs": "ETH"}
for p in pos: p["market"] = MINT.get(mint_of.get(p["custody"]), mint_of.get(p["custody"], "?"))
json.dump({"custody_mints": mint_of}, open("custodies.json", "w"), indent=1)
with open("positions.jsonl", "w") as f:
    for p in pos: f.write(json.dumps(p) + "\n")
print("positions", len(pos), "markets", collections.Counter(p["market"] for p in pos), "sides", collections.Counter(p["side"] for p in pos))
