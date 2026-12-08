#!/usr/bin/env python3
"""For wallets whose every position account was touched in the 24 h before the chain read, find
when each account was created (oldest signature, public RPC). New wallet = every account created
in that 24 h. Writes fresh-new.json."""
import json, urllib.request, time
import os, collections
if not os.path.exists("fresh-cand.json"):
    # wallets whose every position account was touched in the 24 h before the chain read
    g = int(os.path.getmtime("positions.jsonl")); acc = collections.defaultdict(list)
    for l in open("positions.jsonl"):
        p = json.loads(l); acc[p["owner"]].append((p["pk"], p["update_time"]))
    act = [w for w, a in acc.items() if max(t for _, t in a) >= g - 86400]
    cand = {w: [pk for pk, _ in acc[w]] for w in act if min(t for _, t in acc[w]) >= g - 86400}
    json.dump({"gpa_time": g, "active24": len(act), "candidates": cand}, open("fresh-cand.json", "w"))
C = json.load(open("fresh-cand.json")); g = C["gpa_time"]
def rpc(m, p):
    for i in range(8):
        try:
            req = urllib.request.Request("https://api.mainnet-beta.solana.com", json.dumps({"jsonrpc": "2.0", "id": 1, "method": m, "params": p}).encode(), {"content-type": "application/json"})
            r = json.load(urllib.request.urlopen(req, timeout=60))
            if "error" in r: raise RuntimeError(r["error"])
            return r["result"]
        except Exception as e:
            print("err", str(e)[:80], flush=True); time.sleep(1 + i)
    return None
import os, threading, queue
created = json.load(open("fresh-created.json")) if os.path.exists("fresh-created.json") else {}
q = queue.Queue()
for w, pks in C["candidates"].items():
    for pk in pks:
        if pk not in created: q.put(pk)
lock = threading.Lock()
def work():
    while True:
        try: pk = q.get_nowait()
        except queue.Empty: return
        r = rpc("getSignaturesForAddress", [pk, {"limit": 1000}])
        with lock:
            created[pk] = None if r is None else (r[-1]["blockTime"] if len(r) < 1000 and r else 0)
            if len(created) % 100 == 0: print(len(created), time.strftime("%H:%M:%S"), flush=True)
ts = [threading.Thread(target=work) for _ in range(6)]
[t.start() for t in ts]; [t.join() for t in ts]
json.dump(created, open("fresh-created.json", "w"))
new = [w for w, pks in C["candidates"].items() if all(created.get(pk) and created[pk] >= g - 86400 for pk in pks)]
unk = [w for w, pks in C["candidates"].items() if any(created.get(pk) is None for pk in pks)]
json.dump({"gpa_time": g, "active_24h": C["active24"], "candidates": len(C["candidates"]), "new_wallets": len(new), "unknown": len(unk), "new": new}, open("fresh-new.json", "w"))
print("active24", C["active24"], "candidates", len(C["candidates"]), "new", len(new), "unknown", len(unk))
