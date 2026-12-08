#!/usr/bin/env python3
"""Download every Jupiter Perps Position account, in 256 chunks by first byte of the owner key.
Read-only public RPC (getProgramAccounts); writes raw/gpa-XX.json (resumable)."""
import json, urllib.request, os, sys, time
URL = os.environ.get("SOLANA_RPC", "https://api.mainnet-beta.solana.com")
PID = "PERPHjGBqRHArX4DySjwM6UJHiR3sWAatqfdBS2qQJu"
DISC = "VZMoMoKgZQb"  # base58 of account:Position discriminator aabc8fe47a40f7d0
A = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
def b58(x):
    n = int.from_bytes(x, "big"); s = ""
    while n: n, r = divmod(n, 58); s = A[r] + s
    return "1" * (len(x) - len(x.lstrip(b"\0"))) + s
def rpc(m, p):
    req = urllib.request.Request(URL, json.dumps({"jsonrpc": "2.0", "id": 1, "method": m, "params": p}).encode(),
                                 {"content-type": "application/json", "user-agent": "herd-jupiter/0.1"})
    return json.load(urllib.request.urlopen(req, timeout=180))
os.makedirs("raw", exist_ok=True)
for b in range(256):
    f = "raw/gpa-%02x.json" % b
    if os.path.exists(f): continue
    for attempt in range(8):
        try:
            r = rpc("getProgramAccounts", [PID, {"encoding": "base64", "dataSlice": {"offset": 0, "length": 210},
                "filters": [{"dataSize": 216}, {"memcmp": {"offset": 0, "bytes": DISC}}, {"memcmp": {"offset": 8, "bytes": b58(bytes([b]))}}]}])
            if "error" in r: raise RuntimeError(r["error"])
            out = [[a["pubkey"], a["account"]["data"][0]] for a in r["result"]]
            json.dump({"slot_time": time.time(), "n": len(out), "accounts": out}, open(f, "w"))
            print(b, len(out), flush=True); break
        except Exception as e:
            print(b, "retry", attempt, str(e)[:100], flush=True); time.sleep(3 * (attempt + 1))
    else:
        print(b, "FAILED", flush=True)
