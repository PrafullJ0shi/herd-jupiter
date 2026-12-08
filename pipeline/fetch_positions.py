#!/usr/bin/env python3
"""Read every open wallet's positions from the public perps-api /v1/positions (gives the venue's
liquidation price and live PnL). Writes live-positions.json."""
import json, urllib.request, time, threading, queue, os
L = json.load(open("fetch-list.json"))["open"]
q = queue.Queue(); [q.put(w) for w in L]
res = {}; fail = []; lock = threading.Lock()
def get(url):
    for i in range(6):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"user-agent": "herd-jupiter/0.1"}), timeout=40))
        except Exception: time.sleep(1.5 * (i + 1))
    raise RuntimeError(url)
def work():
    while True:
        try: w = q.get_nowait()
        except queue.Empty: return
        try:
            d = get("https://perps-api.jup.ag/v1/positions?walletAddress=" + w)
            keep = ["positionPubkey","marketMint","side","entryPrice","markPrice","size","collateral","leverage","liquidationPrice","pnlAfterFees","pnlBeforeFees","value","createdTime","updatedTime"]
            with lock: res[w] = [{k: p.get(k) for k in keep} for p in d.get("dataList", [])]
        except Exception:
            with lock: fail.append(w)
ts = [threading.Thread(target=work) for _ in range(int(os.environ.get("CONC", "8")))]
t0 = time.time(); [t.start() for t in ts]; [t.join() for t in ts]
json.dump({"readAt": int(t0), "wallets": len(L), "failed": fail, "positions": res}, open("live-positions.json", "w"))
print("done", len(res), "failed", len(fail), round(time.time() - t0), "s")
