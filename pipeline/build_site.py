#!/usr/bin/env python3
"""Render docs/index.html from docs/data/herd.json. Every number on the page comes from that file."""
from __future__ import annotations
import json, os, html, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MKTS = ["SOL", "BTC", "ETH"]
URL = "https://prafullj0shi.github.io/herd-jupiter/"
E = html.escape


def ts(t):
    return datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%-d %b %Y, %H:%M UTC")


def n(x):
    return "-" if x is None else f"{x:,.0f}"


def usd(x):
    if x is None: return "-"
    a = abs(x)
    s = f"${a / 1e6:,.2f}M" if a >= 1e6 else f"${a / 1e3:,.1f}k" if a >= 1e4 else f"${a:,.0f}"
    return ("-" if x < 0 else "") + s


def pct(x, d=0):
    return "-" if x is None else f"{x * 100:.{d}f}%"


def bar(share):
    if share is None: return ""
    return f'<span class="bar" role="img" aria-label="{pct(share)} long"><i style="width:{share * 100:.1f}%"></i></span>'


def lean_words(b):
    if not b or b.get("long_share_usd") is None: return "no positions"
    return f'{pct(b["long_share_wallets"])} of wallets long, {pct(b["long_share_usd"])} of notional long'


def table(head, rows, cls=None):
    h = "".join(f'<th{" class=l" if i == 0 else ""}>{E(c)}</th>' for i, c in enumerate(head))
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f'<div class="wrap"><table{(" class=" + cls) if cls else ""}><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></div>'


def book_row(name, b):
    return [E(name), n(b["wallets"]), f'{n(b["wallets_long"])} / {n(b["wallets_short"])}', usd(b["long_usd"]), usd(b["short_usd"]),
            bar(b["long_share_usd"]) + pct(b["long_share_usd"]), "-" if b["usd_lean"] is None else str(round(abs(b["usd_lean"]) * 100))]


BOOK_HEAD = ["Group", "Wallets", "Long / short wallets", "Long notional", "Short notional", "Long share of notional", "Crowding"]


def divergence(d):
    parts = []
    for k in MKTS:
        h, a = d["herd_open"][k], d["universe"]["markets"][k]
        if h["long_share_usd"] is None or a["long_share_usd"] is None: continue
        parts.append(f'{k}: screened traders {pct(h["long_share_usd"])} long by notional ({n(h["wallets"])} wallets), every open wallet {pct(a["long_share_usd"])} long ({n(a["wallets"])} wallets)')
    return f'<p class="col"><b>Screened traders against the crowd.</b> {E("; ".join(parts))}.</p>' if parts else ""


def drift_section(d):
    x = d.get("drift")
    if not x: return ""
    rows = [[k, n(x["markets"][k]["open_wallets"]), f'{n(x["markets"][k]["wallets_long"])} / {n(x["markets"][k]["wallets_short"])}', usd(x["markets"][k]["long_usd"]), usd(x["markets"][k]["short_usd"]),
             bar(x["markets"][k]["long_share_usd"]) + pct(x["markets"][k]["long_share_usd"])] for k in MKTS]
    part = "" if x["slices_read"] == 256 else f' This read covers {x["slices_read"]} of 256 slices of the account space, so the counts are partial.'
    return f'''<section id="drift"><h2>Beyond Jupiter: Drift</h2>
<p class="col">The same chain read on Drift v2 (<code>dRiftyHA...33UH</code>), Solana's other large perps venue: every <code>User</code> account and the perp positions of every non-idle one, read {ts(d["built_at"])}.{part} Drift is not screened yet, so it does not feed the meter.</p>
<div class="figs"><div><b>{n(x["wallets_ever"])}</b><span>wallets with a Drift account</span></div><div><b>{n(x["user_accounts"])}</b><span>Drift user accounts (sub-accounts)</span></div><div><b>{n(x["wallets_with_open_perp"])}</b><span>wallets with an open perp position</span></div>{"<div><b>" + n(x["wallets_also_on_jupiter"]) + "</b><span>wallets on both venues</span></div><div><b>" + n(d["universe"]["wallets_ever"] + x["wallets_ever"] - x["wallets_also_on_jupiter"]) + "</b><span>unique wallets across Jupiter Perps and Drift</span></div>" if x.get("wallets_also_on_jupiter") is not None else ""}</div>
{table(["Market", "Open wallets", "Long / short wallets", "Long notional", "Short notional", "Long share of notional"], rows)}
<p class="note">Notional is base size times the Binance price at read time. Drift's book includes market makers and vaults, which are not separated out here; {n(x["open_positions_other_markets"])} open positions in other Drift markets are not shown.</p></section>'''


def fresh_blood(d):
    fb = d.get("fresh_blood")
    if not fb: return '<p class="note">New-versus-returning split not computed for this snapshot.</p>'
    rows = [book_row(k, fb["new_markets"][k]) for k in MKTS if fb["new_markets"][k]["wallets"]]
    return f'''<h2>New money or the same wallets?</h2>
<p class="col">Of the {n(fb["active_24h"])} wallets that touched a position in the 24 hours before the chain read, <b>{n(fb["new_wallets"])}</b> had never traded Jupiter Perps before (every position account they own was created in those 24 hours, from the account's oldest transaction) and {n(fb["returning"])} are returning wallets{"; " + n(fb["unknown"]) + " could not be checked" if fb["unknown"] else ""}. {n(fb["new_open_now"])} of the new wallets still hold a position, {usd(fb["new_open_usd"])} of notional.</p>
{table(BOOK_HEAD, rows) if rows else ""}'''


def main():
    d = json.load(open(os.path.join(ROOT, "docs", "data", "herd.json")))
    u, f, m = d["universe"], d["funnel"], d["meter"]
    S = []
    # reading
    rows = []
    for k in MKTS:
        x = m[k]; p = x["plan"]
        plan = "none (WAIT band)" if not p else f'entry {p["entry"]:,}, stop {p["stop"]:,}, TP1 {p["tp1"]:,}, TP2 {p["tp2"]:,}, 48 h time stop'
        st = x["strongest"]
        rows.append([f"<b>{k}</b>", f'<span class="reading{" wait" if x["label"] == "WAIT" else ""}">{x["label"]}</span>', f'{x["score"]:+.1f}',
                     f'{x["inputs_with_data"]} of {x["inputs_total"]}', f'<span class="wrapcell">{E(st["name"] + ": " + st["detail"]) if st else "-"}</span>', E(plan)])
    S.append(f'''<section id="reading"><p class="kicker">The reading, built {ts(d["built_at"])}</p><h2>SOL, BTC and ETH on Jupiter Perps: what the herd says</h2>
<span class="tag">{E(d["label"])}</span>
{table(["Market", "Reading", "Score", "Inputs with data", "Strongest input", "Trade plan"], rows)}
<p class="note">Each input is scaled from -1 (short) to +1 (long); the score is 100 times their average, multiplied by 0.75 when the last 24 hours were unusually volatile. BUY at +30 or above, SELL at -30 or below, otherwise WAIT. The stop is 3 times the 1-hour ATR from entry (1R), TP1 is 2R, TP2 is 4R, with a 48-hour time stop: Herd of Top Traders' rules, unchanged. No backtest exists for this meter on Jupiter yet, so it has shown no edge.</p>
<p id="live">Live prices load here when JavaScript runs.</p></section>''')
    # herd behind the call
    hs = d["herd_size"]
    rows = []
    for k in MKTS:
        rows.append(book_row(f"{k}: screened traders", d["herd_open"][k]))
        rows.append(book_row(f"{k}: persistent traders", d["persistent_open"][k]))
        rows.append(book_row(f"{k}: every open wallet", {**u["markets"][k]}))
    S.append(f'''<section id="herd"><h2>The herd behind the call</h2>
<p class="col">The screen below found <b>{n(hs["strict"])}</b> strict and <b>{n(hs["probable"])}</b> probable real traders among the wallets whose 30-day trades were read; {n(hs["with_open_positions"])} of them hold a position now and {n(hs["persistent"])} were in profit in both halves of the 30 days (persistent). Crowding is 100 times the gap between long and short notional over their sum: 0 is an even split, 100 is one-sided.</p>
{divergence(d)}{table(BOOK_HEAD, rows)}</section>''')
    # universe
    rows = [[k, n(u["markets"][k]["wallets_ever"]), n(u["markets"][k]["open_wallets"]), f'{n(u["markets"][k]["long_accounts"])} / {n(u["markets"][k]["short_accounts"])}',
             usd(u["markets"][k]["long_usd"]), usd(u["markets"][k]["short_usd"])] for k in MKTS]
    S.append(f'''<section id="universe"><h2>Every wallet that has traded Jupiter Perps</h2>
<p class="col">Read straight from the chain: every Position account of the Jupiter Perpetuals program (<code>PERPHjGB...qJu</code>), {ts(u["read_at"])}. Jupiter keeps a position account after it is closed, with size zero, so the accounts list every wallet that has ever opened a position.</p>
<div class="figs"><div><b>{n(u["wallets_ever"])}</b><span>wallets that have ever traded</span></div><div><b>{n(u["open_wallets"])}</b><span>wallets with a position open</span></div>
<div><b>{usd(u["open_usd"])}</b><span>open notional ({usd(u["open_collateral_usd"])} collateral)</span></div><div><b>{n(u["active_30d"])}</b><span>wallets active in 30 days</span></div>
<div><b>{n(u["active_24h"])}</b><span>wallets active in 24 hours</span></div></div>
{table(["Market", "Wallets ever", "Open wallets", "Open long / short positions", "Long notional", "Short notional"], rows)}
<p class="note">For scale: Herd of Top Traders lists 1,900,728 Hyperliquid addresses collected from many sources. Jupiter's {n(u["wallets_ever"])} is a complete on-chain count, not a sample, so the two are not like for like. Wallets are counted per market, so the market rows overlap.</p></section>''')
    # funnel
    def frow(name, s):
        return [E(name), n(s["read"]), n(s["fail_A_size"]), n(s["fail_B_profit"]), n(s["fail_C"]), n(s["strict"]), n(s["probable"])]
    reasons = ", ".join(f"{E(r)} {n(c)}" for r, c in f["all_read"]["fail_C_reasons"])
    S.append(f'''<section id="funnel"><h2>How the real traders are found</h2>
<p class="col">Herd of Top Traders' screen, cheapest check first, run on each wallet's Jupiter Perps trades from {ts(f["window_start"])} to {ts(f["window_end"])}. Stage A: at least $2,000 at stake (open collateral plus open PnL, or the largest collateral posted in the window if nothing is open). Stage B: 30-day gain above zero after fees, counting open PnL. Stage C: hard rejects for wash trading, market making, hedging and scheduled bots, then the strict human test (at least 5 round trips and 5 active days on Jupiter, best hour at most half the profit, and with 40 or more trades a quiet stretch of 4 hours, irregular timing and at most 35% repeated sizes), with the scored "probable" model as the fallback.</p>
{table(["Wallets", "Read", "Fail A (size)", "Fail B (profit)", "Fail C", "Strict", "Probable"], [frow("Open now", f["open_wallets"]), frow("All wallets read so far", f["all_read"])])}
<p class="note">{n(f["ingested"])} wallets ingested, {n(f["open_now"])} open now, {n(f["active_30d"])} active in 30 days; {n(f["queued"])} queued for trade reads, {n(f["all_read"]["read"])} read when this page was built. Stage C reasons: {reasons}.</p></section>''')
    # cascade
    rows = []
    for k in MKTS:
        c = d["cascade_all_open"][k]
        for side in ("long", "short"):
            rows.append([f"{k} {side}s", usd(c[side]["usd"])] + [f'{usd(b[1])} <span class="small">({b[2]})</span>' for b in c[side]["bands"]])
    words = " ".join(f'{k}: a 5% fall would reach the liquidation price of {usd(d["cascade_all_open"][k]["move_5pct_down_liquidates_usd"])} of longs, a 5% rise {usd(d["cascade_all_open"][k]["move_5pct_up_liquidates_usd"])} of shorts.' for k in MKTS)
    bands = [b[0] for b in d["cascade_all_open"]["SOL"]["long"]["bands"]]
    S.append(f'''<section id="cascade"><h2>Which side gets squeezed first</h2>
<p class="col">Open notional by distance from the liquidation price Jupiter reports, for every open wallet ({n(d["live_positions"]["positions"])} positions read {ts(d["live_positions"]["read_at"])}). {E(words)}</p>
{table(["Side", "Open notional"] + bands, rows)}
<p class="note">This counts positions at their own liquidation prices. It does not model market impact or a chain reaction; a real cascade depends on liquidity. Check any wallet's own positions on the <a href="liq/">liquidation-distance page</a>.</p></section>''')
    # tiers, multi, concentration
    rows = []
    for t in d["tiers"]:
        for k in MKTS:
            b = t["markets"][k]
            if b["wallets"]: rows.append(book_row(f'{t["tier"]} ({n(t["wallets"])} wallets): {k}', b))
    mm = d["multi_market"]; c = d["concentration"]
    rows2 = [book_row(f"{k}", mm["markets"][k]) for k in MKTS]
    S.append(f'''<section id="tiers"><h2>Do big wallets lean differently from small ones?</h2>
<p class="col">Open wallets grouped by the collateral they have in open positions.</p>{table(BOOK_HEAD, rows)}
<h2>Wallets open in two or more markets</h2>
<p class="col">{n(mm["wallets"])} wallets hold positions in at least two of SOL, BTC and ETH ({n(mm["three_markets"])} in all three), with {usd(mm["open_usd"])} of notional, {pct(mm["share_of_open_usd"])} of the open book.</p>{table(BOOK_HEAD, rows2)}
<h2>How concentrated is the open book?</h2>
<div class="figs"><div><b>{pct(c["top1pct_share"])}</b><span>of open notional in the top 1% of wallets</span></div><div><b>{pct(c["top10pct_share"])}</b><span>in the top 10%</span></div>
<div><b>{n(c["wallets_for_half"])}</b><span>wallets hold half of it</span></div><div><b>{c["effective_wallets"]}</b><span>effective number of wallets (inverse Herfindahl)</span></div>
<div><b>{pct(c["largest_wallet_share"], 1)}</b><span>held by the single largest wallet</span></div></div>
<p class="note">When a few wallets hold most of the notional, a lean by notional is mostly their lean. The count-based inputs in the meter are there for that reason.</p></section>''')
    # fresh and ghost
    rows = []
    for k in MKTS:
        a, b = d["fresh_60min"][k], d["fresh_24h"][k]
        rows.append([k, f'{n(a["wallets_long"])} / {n(a["wallets_short"])}', f'{usd(a["long_usd"])} / {usd(a["short_usd"])}', f'{n(b["wallets_long"])} / {n(b["wallets_short"])}', f'{usd(b["long_usd"])} / {usd(b["short_usd"])}'])
    g = d["ghost"]
    S.append(f'''<section id="fresh"><h2>Fresh entries</h2>
<p class="col">Open positions of at least $100 whose current position was opened in the hour, or the day, before the chain read.</p>
{table(["Market", "Last hour: long / short wallets", "Long / short notional", "Last 24 h: long / short wallets", "Long / short notional"], rows)}
{fresh_blood(d)}
<h2>The ghost book</h2>
<p class="col">{n(g["closed_accounts"])} of the position accounts are closed (size zero) and {n(g["open_accounts"])} are open. When the closed ones were last touched:</p>
{table(["Last touched", "Closed position accounts", "Wallets with nothing open"], [[E(a), n(b), n(c2)] for (a, b), (_, c2) in zip(g["closed_by_last_touch"], g["wallets_nothing_open_by_last_touch"])])}</section>''')
    # leaderboard
    rows = [[f'<span class="mono">{E(r["wallet"])}</span>', E(r["status"]), f'{r["quality"]:.3f}', usd(r["net_30d"]), usd(r["open_pnl"]), n(r["round_trips"]), n(r["active_days"]),
             "-" if r["median_hold_min"] is None else (f'{r["median_hold_min"] / 60:.1f} h' if r["median_hold_min"] >= 60 else f'{r["median_hold_min"]:.0f} min'), "yes" if r["persistent"] else "no", f'<span class="wrapcell">{E(r["open"])}</span>'] for r in d["leaderboard"]]
    S.append(f'''<section id="board"><h2>Leaderboard</h2><p class="col">Screened traders ranked by Herd's quality score (0.4 times Sharpe over 3, 0.3 times the share of green days, 0.2 times profit factor over 5, 0.1 times hourly buckets over 50, shrunk for small samples). 30-day figures are after fees. Past profit does not predict future profit.</p>
{table(["Wallet", "Status", "Quality", "Net 30 d", "Open PnL", "Round trips", "Active days", "Median hold", "Persistent", "Open now"], rows)}</section>''')
    # inputs
    rows = []
    for k in MKTS:
        for i in m[k]["inputs"]:
            rows.append([f"{k}: {E(i['name'])}", "no data" if i["value"] is None else f'{i["value"]:+.2f}', f'<span class="wrapcell">{E(i["detail"])}</span>'])
    lq = d["liquidations_24h"]; cw = d["capitulation_waves"]
    S.append(f'''<section id="inputs"><h2>How the call is made</h2><p class="col">Every input, its value and what it is made of. An input with too little data is left out of the average rather than set to zero.</p>
{table(["Input", "Value", "From"], rows)}
<p class="note">Capitulation waves (the Capitulation Clock idea: at least three screened traders closing at a loss in one market within 30 minutes) in the 30-day window: {n(cw["count"])}. Not tested for what price did next.</p></section>''')
    S.append(drift_section(d))
    # ported
    S.append('''<section id="ported"><h2>What was ported from Herd, and what was not</h2>
<p class="col">The full list, with reasons, is in the <a href="https://github.com/PrafullJ0shi/herd-jupiter#what-was-ported">README</a>. In short: the wallet screen, herd lean, persistence, fresh entries, the meter and its trade plan, crowding, liquidation clusters, capitulation waves, the leaderboard, the history file and the hash-locked call ledger are ported. Funding-rate inputs, the copy-trading backtests, Sweep Radar, Copy-Lag Lab, Leader Graph and Skill Half-Life are not: Jupiter Perps has no funding rate (it charges borrow fees) and no order book, and the trade history read here covers 30 days.</p></section>''')
    body = "\n".join(S)
    desc = f'Read-only tracker of Jupiter Perps traders on Solana: {u["wallets_ever"]:,} wallets read on-chain, screened with Herd of Top Traders\' method, and their long/short lean, crowding and liquidation risk for SOL, BTC and ETH.'
    page = f'''<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Herd Jupiter: what real Jupiter Perps traders hold in SOL, BTC and ETH</title>
<meta name="description" content="{E(desc)}"><meta name="author" content="Prafull Joshi"><link rel="canonical" href="{URL}">
<meta property="og:type" content="website"><meta property="og:site_name" content="Herd Jupiter"><meta property="og:title" content="Herd Jupiter: what real Jupiter Perps traders hold">
<meta property="og:description" content="{E(desc)}"><meta property="og:url" content="{URL}"><meta property="og:image" content="{URL}assets/social-preview.png">
<meta property="og:image:width" content="1280"><meta property="og:image:height" content="640"><meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="Herd Jupiter: what real Jupiter Perps traders hold"><meta name="twitter:description" content="{E(desc)}"><meta name="twitter:image" content="{URL}assets/social-preview.png">
<link rel="icon" href="favicon.svg" type="image/svg+xml">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Source+Serif+4:opsz,wght@8..60,400;8..60,600&family=IBM+Plex+Sans:wght@400;500;600&family=IBM+Plex+Mono:wght@400&display=swap" rel="stylesheet">
<link rel="stylesheet" href="style.css">
<script type="application/ld+json">{json.dumps({"@context": "https://schema.org", "@type": "WebApplication", "name": "Herd Jupiter", "url": URL, "applicationCategory": "FinanceApplication", "operatingSystem": "Any", "author": {"@type": "Person", "name": "Prafull Joshi"}, "description": desc, "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"}})}</script>
</head><body><main>
<p class="kicker">Herd Jupiter</p>
<h1>What real Jupiter Perps traders hold in SOL, BTC and ETH</h1>
<p class="col">Herd of Top Traders, ported from Hyperliquid to Jupiter Perps on Solana. It reads every wallet that has ever opened a Jupiter Perps position from the chain, screens out bots, market makers, hedgers and one-off winners, and shows which way the remaining traders lean, how crowded each side is and which side sits closest to liquidation. Read-only: no keys, no wallet connection, no backend.</p>
<nav><a href="#reading">Reading</a><a href="#herd">Herd</a><a href="#universe">Universe</a><a href="#funnel">Screen</a><a href="#cascade">Squeeze risk</a><a href="#tiers">Tiers</a><a href="#fresh">Fresh entries</a><a href="#board">Leaderboard</a><a href="#inputs">Inputs</a><a href="#drift">Drift</a><a href="liq/">Liquidation distance</a><a href="https://github.com/PrafullJ0shi/herd-jupiter">Source</a></nav>
{body}
<footer>Data: Jupiter Perpetuals program accounts (Solana mainnet, public RPC), Jupiter Perps API (<code>perps-api.jup.ag</code>), Binance public 1-hour candles. Snapshot files: <a href="data/herd.json">herd.json</a>, <a href="data/history.json">history.json</a>, <a href="data/calls.json">calls.json</a>. Wallets are shown by short address. Not financial advice. Built with AI-assisted coding by Prafull Joshi. <a href="https://github.com/PrafullJ0shi/herd-jupiter">Source, method and tests</a>. Liquidation-distance component from <a href="https://github.com/PrafullJ0shi/liqwatch">liqwatch</a>.</footer>
</main><script src="herd-lib.js"></script><script src="live.js"></script></body></html>'''
    open(os.path.join(ROOT, "docs", "index.html"), "w").write(page)
    print("wrote docs/index.html", len(page))


if __name__ == "__main__":
    main()
