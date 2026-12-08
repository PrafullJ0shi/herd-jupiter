#!/usr/bin/env python3
"""Fill the README's STATS block from docs/data/herd.json and the TESTS block from a test log."""
import json, os, re, sys, datetime
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
d = json.load(open(os.path.join(ROOT, "docs", "data", "herd.json")))
u, f, hs, m = d["universe"], d["funnel"], d["herd_size"], d["meter"]
ts = lambda t: datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%-d %b %Y, %H:%M UTC")
usd = lambda x: f"${x / 1e6:,.2f}M" if abs(x) >= 1e6 else f"${x:,.0f}"
L = [f"Built {ts(d['built_at'])} from the files in `docs/data/`. Chain read {ts(u['read_at'])}.", "", "| Measure | Value |", "|---|---|",
     f"| Wallets that have ever opened a Jupiter Perps position | **{u['wallets_ever']:,}** ({u['position_accounts']:,} position accounts) |",
     f"| Wallets with a position open | {u['open_wallets']:,} ({u['open_accounts']:,} positions, {usd(u['open_usd'])} notional, {usd(u['open_collateral_usd'])} collateral) |",
     f"| Wallets active in 30 days / 7 days / 24 hours | {u['active_30d']:,} / {u['active_7d']:,} / {u['active_24h']:,} |"]
a = f["all_read"]
L.append(f"| Screen (wallets read: {a['read']:,}) | stage A failed {a['fail_A_size']:,}, stage B failed {a['fail_B_profit']:,}, stage C failed {a['fail_C']:,}; **{a['strict']:,} strict + {a['probable']:,} probable** real traders |")
L.append(f"| Screened traders holding a position now | {hs['with_open_positions']:,} of {hs['strict'] + hs['probable']:,} ({hs['persistent']:,} of the {hs['strict'] + hs['probable']:,} were in profit in both halves of the 30 days) |")
for k in ["SOL", "BTC", "ETH"]:
    b = d["herd_open"][k]; o = u["markets"][k]; x = m[k]
    hl = f"{b['wallets_long']} long / {b['wallets_short']} short wallets, {b['long_share_usd'] * 100:.0f}% of notional long" if b["long_share_usd"] is not None else "no screened holders"
    L.append(f"| {k} | Reading **{x['label']}** ({x['score']:+.1f}, {x['inputs_with_data']} of {x['inputs_total']} inputs). Screened: {hl}. Every open wallet: {o['wallets_long']:,} long / {o['wallets_short']:,} short, {o['long_share_usd'] * 100:.0f}% of notional long |")
fb = d.get("fresh_blood")
if fb: L.append(f"| New money | of {fb['active_24h']:,} wallets active in the 24 hours before the chain read, {fb['new_wallets']:,} had never traded Jupiter Perps before |")
dr = d.get("drift")
if dr and dr.get("wallets_also_on_jupiter") is not None:
    L.append(f"| Drift (not screened yet) | {dr['wallets_ever']:,} wallets, {dr['wallets_with_open_perp']:,} with an open perp position; {dr['wallets_also_on_jupiter']:,} also on Jupiter; {u['wallets_ever'] + dr['wallets_ever'] - dr['wallets_also_on_jupiter']:,} unique wallets across both |")
c = d["concentration"]
L.append(f"| Concentration | top 1% of open wallets hold {c['top1pct_share'] * 100:.0f}% of open notional, top 10% hold {c['top10pct_share'] * 100:.0f}%; {c['wallets_for_half']:,} wallets hold half |")
r = open(os.path.join(ROOT, "README.md")).read()
r = re.sub(r"<!--STATS-->.*?<!--/STATS-->", "<!--STATS-->\n" + "\n".join(L) + "\n<!--/STATS-->", r, flags=re.S)
if len(sys.argv) > 1:
    r = re.sub(r"<!--TESTS-->.*?<!--/TESTS-->", "<!--TESTS-->\n" + open(sys.argv[1]).read().strip() + "\n<!--/TESTS-->", r, flags=re.S)
open(os.path.join(ROOT, "README.md"), "w").write(r)
print("\n".join(L))
