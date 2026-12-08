#!/usr/bin/env python3
"""Fetch each wallet's Jupiter Perps trades (Increase/Decrease events) in the 30-day window from
the public perps-api /v1/trades index. Resumable: one line per wallet in trades.jsonl."""
import json, urllib.request, time, sys, os, threading, queue
L = json.load(open("fetch-list.json")); A, B = L["window_start"], L["window_end"]
order = L["open"] + L["active_closed"]
done = set()
if os.path.exists("trades.jsonl"):
    for l in open("trades.jsonl"):
        try: done.add(json.loads(l)["w"])
        except Exception: pass
q = queue.Queue()
for w in order:
    if w not in done: q.put(w)
lock = threading.Lock(); out = open("trades.jsonl", "a"); n = [0]
def get(url):
    for i in range(8):
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, headers={"user-agent": "herd-jupiter/0.1"}), timeout=60)
            return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504): time.sleep(2 * (i + 1)); continue
            raise
        except Exception: time.sleep(2 * (i + 1))
    raise RuntimeError("failed " + url)
def work():
    while True:
        try: w = q.get_nowait()
        except queue.Empty: return
        rows, start, err = [], 0, None
        try:
            while True:
                d = get(f"https://perps-api.jup.ag/v1/trades?walletAddress={w}&createdAtAfter={A}&start={start}&end={start+500}")
                rows += d.get("dataList", [])
                if len(d.get("dataList", [])) < 500: break
                if start >= 4500: err = "truncated_5000"; break
                start += 500
        except Exception as e: err = str(e)[:120]
        keep = ["action","orderType","side","mint","price","size","collateralUsdDelta","fee","liquidationFee","pnl","createdTime","positionPubkey","owner","txHash"]
        with lock:
            out.write(json.dumps({"w": w, "err": err, "t": [{k: x.get(k) for k in keep} for x in rows]}) + "\n"); out.flush()
            n[0] += 1
            if n[0] % 200 == 0: print(n[0], "wallets", time.strftime("%H:%M:%S"), flush=True)
ts = [threading.Thread(target=work) for _ in range(int(os.environ.get("CONC", "8")))]
[t.start() for t in ts]; [t.join() for t in ts]
print("DONE", n[0], flush=True)
