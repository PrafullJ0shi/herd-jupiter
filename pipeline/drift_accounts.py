#!/usr/bin/env python3
"""Every Drift v2 User account (program dRiftyHA39MWEi3m9aunc5MzRF1JYuBsbn6VPcn33UH), in 256 slices by the
first byte of the authority. Three read-only passes per slice: authority (8..40), account stats
(4272..4356) and, for non-idle accounts only, the eight perp positions (424..1192)."""
import json, urllib.request, os, time, hashlib
URL = os.environ.get("SOLANA_RPC", "https://api.mainnet-beta.solana.com")
PID = "dRiftyHA39MWEi3m9aunc5MzRF1JYuBsbn6VPcn33UH"
A = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
def b58(x):
    n = int.from_bytes(x, "big"); s = ""
    while n: n, r = divmod(n, 58); s = A[r] + s
    return "1" * (len(x) - len(x.lstrip(b"\0"))) + s
DISC = b58(hashlib.sha256(b"account:User").digest()[:8])
def rpc(p):
    for i in range(8):
        try:
            req = urllib.request.Request(URL, json.dumps({"jsonrpc": "2.0", "id": 1, "method": "getProgramAccounts", "params": [PID, p]}).encode(), {"content-type": "application/json"})
            r = json.load(urllib.request.urlopen(req, timeout=180))
            if "error" in r: raise RuntimeError(r["error"])
            return r["result"]
        except Exception as e:
            print("retry", i, str(e)[:80], flush=True); time.sleep(3 * (i + 1))
    raise RuntimeError("failed")
for b in range(256):
    f = "drift/user-%02x.json" % b
    if os.path.exists(f): continue
    base = [{"dataSize": 4376}, {"memcmp": {"offset": 0, "bytes": DISC}}, {"memcmp": {"offset": 8, "bytes": b58(bytes([b]))}}]
    auth = rpc({"encoding": "base64", "dataSlice": {"offset": 8, "length": 32}, "filters": base})
    stats = rpc({"encoding": "base64", "dataSlice": {"offset": 4272, "length": 84}, "filters": base})
    perp = rpc({"encoding": "base64", "dataSlice": {"offset": 424, "length": 768}, "filters": base + [{"memcmp": {"offset": 4350, "bytes": b58(b"\0")}}]})
    json.dump({"auth": [[a["pubkey"], a["account"]["data"][0]] for a in auth], "stats": [[a["pubkey"], a["account"]["data"][0]] for a in stats],
               "perp": [[a["pubkey"], a["account"]["data"][0]] for a in perp]}, open(f, "w"))
    print(b, len(auth), len(perp), flush=True)
