<p align="center"><a href="https://prafullj0shi.github.io/herd-jupiter/"><img src="docs/assets/banner.png" alt="Herd Jupiter: what real Jupiter Perps traders hold in SOL, BTC and ETH, with the screened traders' long share per market" width="100%"></a></p>

<p align="center">
  <a href="https://prafullj0shi.github.io/herd-jupiter/"><img alt="Live site" src="https://img.shields.io/badge/site-live-A3123A"></a>
  <img alt="Data: Solana on-chain, read-only" src="https://img.shields.io/badge/data-on--chain%2C%20read--only-1B1A18">
  <img alt="Meter: paper, untested" src="https://img.shields.io/badge/meter-paper%2C%20untested-5D5A53">
  <a href="#tests"><img alt="Tests" src="https://img.shields.io/badge/tests-29%20passing-5D5A53"></a>
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-5D5A53"></a>
</p>

# Herd Jupiter: a Jupiter Perps smart-money tracker for SOL, BTC and ETH on Solana

**What screened, real Jupiter Perps traders hold right now, how they were found, which side is crowded, and which side sits closest to liquidation.**

Herd Jupiter is [Herd of Top Traders](https://github.com/PrafullJ0shi/herd-of-top-traders) ported from Hyperliquid to
[Jupiter Perps](https://jup.ag/perps) on Solana. It reads every wallet that has ever opened a Jupiter Perps position
straight from the chain, runs Herd's wallet screen on their trades (bots, market makers, hedgers, wash traders and
one-off winners out), and shows which way the remaining traders lean in SOL, BTC and ETH. It also shows the whole open
book: how crowded each side is, how much of each side sits near its liquidation price, who is new money, and how
concentrated the book is. The liquidation-distance tool [liqwatch](https://github.com/PrafullJ0shi/liqwatch) is built in
as a component.

It is read-only: public data, no keys, no wallet connection, no orders, no backend. The reading is labelled
**paper / untested, not advice**: no test has shown that following it pays.

**Live page:** https://prafullj0shi.github.io/herd-jupiter/ ·
**Liquidation distance for any wallet:** https://prafullj0shi.github.io/herd-jupiter/liq/

<p align="center"><a href="https://prafullj0shi.github.io/herd-jupiter/"><img src="docs/assets/screenshot.png" alt="The live page: reading per market, the herd behind it and the universe of Jupiter Perps wallets" width="900"></a></p>

## Live numbers

<!--STATS-->
Built 8 Dec 2026, 13:11 UTC from the files in `docs/data/`. Chain read 8 Dec 2026, 12:15 UTC.

| Measure | Value |
|---|---|
| Wallets that have ever opened a Jupiter Perps position | **433,143** (897,348 position accounts) |
| Wallets with a position open | 4,009 (4,800 positions, $57.17M notional, $18.98M collateral) |
| Wallets active in 30 days / 7 days / 24 hours | 18,600 / 11,235 / 2,303 |
| Screen (wallets read: 19,279) | stage A failed 16,466, stage B failed 1,598, stage C failed 1,084; **73 strict + 58 probable** real traders |
| Screened traders holding a position now | 36 of 131 (66 of the 131 were in profit in both halves of the 30 days) |
| SOL | Reading **WAIT** (+8.2, 14 of 14 inputs). Screened: 14 long / 15 short wallets, 30% of notional long. Every open wallet: 2,254 long / 493 short, 86% of notional long |
| BTC | Reading **WAIT** (+3.8, 14 of 14 inputs). Screened: 5 long / 10 short wallets, 48% of notional long. Every open wallet: 1,079 long / 366 short, 65% of notional long |
| ETH | Reading **WAIT** (+16.7, 10 of 14 inputs). Screened: 3 long / 2 short wallets, 90% of notional long. Every open wallet: 356 long / 105 short, 70% of notional long |
| New money | of 2,303 wallets active in the 24 hours before the chain read, 139 had never traded Jupiter Perps before |
| Drift (not screened yet) | 182,583 wallets, 4,444 with an open perp position; 40,846 also on Jupiter; 574,880 unique wallets across both |
| Concentration | top 1% of open wallets hold 49% of open notional, top 10% hold 85%; 42 wallets hold half |
<!--/STATS-->

## What it does

- **Universe from the chain.** `getProgramAccounts` on the Jupiter Perpetuals program
  (`PERPHjGBqRHArX4DySjwM6UJHiR3sWAatqfdBS2qQJu`), filtered to `Position` accounts (216 bytes, Anchor discriminator
  `aabc8fe47a40f7d0`). Jupiter keeps a position account after the position closes (size zero), so the list covers every
  wallet that has ever opened a position, not a sample.
- **Herd's screen on Jupiter trades.** Each wallet's 30-day Increase, Decrease and liquidation events, from the public
  Jupiter Perps trade index (each row carries its transaction hash, so it can be checked on-chain), go through Herd's
  stages A (size), B (profit), C (hard rejects, strict human test, scored "probable" fallback).
- **The herd lean.** Long and short wallets and notional per market for the screened traders, the persistent ones
  (in profit in both halves of the 30 days) and every open wallet, with a crowding score.
- **The meter.** Up to 14 inputs per market averaged into one score; BUY at +30, SELL at -30, otherwise WAIT, times 0.75
  in high volatility. A BUY or SELL comes with Herd's trade plan: stop 3 x 1-hour ATR, TP1 2R, TP2 4R, 48-hour time stop.
- **Squeeze risk.** Open notional by distance to the liquidation price Jupiter reports, per side and market: which side a
  5% move would reach first.
- **Creative views of the open book.** Size tiers by collateral, wallets open in two or more markets, concentration (top
  1% and 10% share, effective number of wallets), fresh entries in the last hour and day, new wallets against returning
  ones, and the "ghost book" of closed accounts by when they were last touched.
- **Leaderboard** of screened traders by Herd's quality score, by short address.
- **History and a hash-locked call ledger.** Every build appends to `docs/data/history.json`; every BUY or SELL is
  written to `docs/data/calls.json` with a SHA-256 of the call, the Blind Test Arena idea.
- **Liquidation distance for any wallet** (liqwatch): paste a Solana address to see each Jupiter Perps position's
  liquidation price, distance and modelled touch probability, with browser alerts.

## What was ported

Every feature of Herd of Top Traders and the nine Side Quest of Herd projects, and what happened to it on Jupiter.

| Herd feature | On Jupiter | Notes |
|---|---|---|
| Ingest every address into one table | Ported, and complete | Every `Position` account from the chain instead of leaderboard and feed scraping |
| Stage A: account value at least $2,000 | Ported, adapted | Jupiter has no account balance; equity is open collateral plus open PnL, or the largest collateral posted in the window when nothing is open |
| Stage B: 30-day PnL above zero | Ported | Realised PnL after fees (`pnl - fee` per trade) plus open PnL after fees |
| Stage C hard rejects: wash, market maker, hedger, scheduled bot | Ported | Same thresholds. Wallets with more than 5,000 trades in 30 days are rejected at the fill-rate check (the read is capped there) |
| Strict human test | Ported, adapted | Minimums lowered to 5 round trips and 5 active days, because Jupiter traders make fewer, larger trades. The deposit/withdrawal test is dropped: collateral moves with each trade |
| Probable fallback (human probability at least 0.60, quality at least 0.25) | Ported | Same log-odds terms and quality formula |
| Quality score 0.4 Sharpe/3 + 0.3 green days + 0.2 PF/5 + 0.1 buckets/50, shrunk for small samples | Ported | Same code path as `research/audit/model.py` |
| Persistent traders | Ported, adapted | In profit in both halves of the 30-day window (Herd used a separate earlier window) |
| Fresh entries of at least $100 | Ported | From each open account's open time, last hour and last day before the chain read |
| Herd lean by count and size | Ported | For screened, persistent and every open wallet |
| Meter with BUY/SELL at plus or minus 30, x0.75 in high volatility | Ported | 14 inputs instead of 16 (see below) |
| Funding input | Not ported | Jupiter Perps has no funding rate. It charges hourly borrow fees, shown on the page but not used as a lean |
| Open interest input | Replaced | Long and short notional of every open wallet, which is the venue's open interest by side |
| Liquidations input | Ported | Liquidations in the last 24 hours among the wallets read |
| Stop clusters | Replaced | Notional within 5% of liquidation, per side |
| 1-hour and 4-hour trend | Ported | Binance public 1-hour candles, plus 24 hours |
| Named public wallets | Not ported | No source on Solana pairs Jupiter Perps wallets with public names that could be checked in the time available |
| Trade plan: 3 x ATR stop, TP1 2R, TP2 4R, 48 h | Ported | ATR(14) on 1-hour candles |
| Copy-trading backtests and edge rounds | Not ported yet | The trade read covers 30 days; Herd's tests needed a year of fills |
| Live feed of opens and closes | Partly | Fresh entries and new wallets; no streaming feed |
| 3D herd | Not ported | Kept the page to tables and bars, per DESIGN.md |
| Side Quest: Blind Test Arena | Ported | Hash-locked call ledger |
| Side Quest: Crowd Crack | Ported | Crowding score per group |
| Side Quest: Capitulation Clock | Ported (counting only) | Waves of three or more screened traders closing at a loss within 30 minutes; not tested for what came next |
| Side Quest: Trader Fingerprint | Partly | Hold time, round trips, active days and timing tests per wallet in `data/funnel-wallets.csv.gz` |
| Side Quest: Perps Sentiment Meter | Not ported | Needs X and news reads, outside this repository's read-only public sources |
| Side Quest: Sweep Radar, Copy-Lag Lab | Not applicable | Jupiter fills at the oracle price with no order book, so there are no sweeps and no queue to lag behind |
| Side Quest: Leader Graph, Skill Half-Life | Not yet | Need months of history |

## Method

1. **Read the chain.** `pipeline/fetch_accounts.py` pulls every `Position` account in 256 slices (by the first byte of
   the owner key) from the public Solana RPC; `pipeline/decode_accounts.py` decodes owner, custody, side, entry price,
   size, collateral, open and update times. The layout was checked against the Jupiter API for a live position.
2. **Read positions and trades.** `pipeline/fetch_positions.py` reads every open wallet's positions (with Jupiter's
   liquidation price); `pipeline/fetch_trades.py` reads 30 days of trades for every open wallet first, then every
   wallet active in 30 days.
3. **Screen.** `pipeline/screen.py` rebuilds round trips per position account and applies Herd's screen.
4. **Build.** `pipeline/analyse.py` writes `docs/data/herd.json`, `history.json`, `calls.json` and
   `data/funnel-wallets.csv.gz`; `pipeline/build_site.py` renders the page; `pipeline/make_images.py` draws the banner.

Details and every threshold: [docs/METHOD.md](docs/METHOD.md).

## Run it

You need Python 3.10+ (with Pillow for the images) and Node.js 18+. On Windows (PowerShell):

```powershell
git clone https://github.com/PrafullJ0shi/herd-jupiter
cd herd-jupiter
npm test
python -m http.server -d docs 8000
```

Then open http://localhost:8000. To rebuild the data (about an hour on the free public endpoints):

```bash
mkdir -p work && cd work
python3 ../pipeline/fetch_accounts.py && python3 ../pipeline/decode_accounts.py
python3 ../pipeline/fetch_positions.py && python3 ../pipeline/fetch_trades.py
python3 ../pipeline/fresh_new.py                                   # new vs returning wallets
python3 ../pipeline/drift_accounts.py && python3 ../pipeline/drift_decode.py --overlap   # optional: Drift
cd .. && python3 pipeline/analyse.py work && python3 pipeline/build_site.py && python3 pipeline/make_images.py
```

## Tests

`npm test` runs the Node tests for the meter maths and the liqwatch component, and the Python tests for the screen.

<!--TESTS-->
`npm test` on 8 December 2026: 20 Node tests passed, 0 failed; 9 Python tests passed, 0 failed.
<!--/TESTS-->

## Project structure

```text
docs/index.html, style.css          the page (rendered by pipeline/build_site.py)
docs/herd-lib.js, live.js           meter maths and the live strip
docs/liq/                           liqwatch, the liquidation-distance component
docs/data/                          herd.json snapshot, history.json, calls.json
data/                               every wallet (jupiter-perps-wallets.csv.gz), screen results (funnel-wallets.csv.gz)
pipeline/                           chain read, API reads, screen, analysis, page and image builds
tests/                              Node and Python tests
```

## Documentation

[Design](DESIGN.md) · [Method](docs/METHOD.md) · [liqwatch method](docs/liq/LIQ-METHOD.md) · [Changelog](CHANGELOG.md) · [Roadmap](#roadmap)

## Roadmap

- Read 30-day trades for every wallet active in 30 days, not only the ones read so far.
- Rebuild on a schedule so `history.json` grows, then grade the hash-locked calls after 48 hours.
- Decode the Increase, Decrease and liquidation events from transactions directly, as a second source next to the trade index.
- Screen Drift traders too (the Drift universe and open book are read already) so the herd covers more than one Solana perps venue.
- A preregistered test of the meter once there are enough logged calls.

## Limits

- No test has shown that following this reading makes money. It describes what these wallets hold.
- Trade history comes from Jupiter's public trade index, not from decoding transactions in this repository; each row has
  its transaction hash for checking.
- Stage A on Jupiter is not the same measure as Herd's account value. Wallets with nothing open are sized by the largest
  collateral they posted.
- The snapshot is a point in time. The page shows when each part was read.
- Not financial advice. Leveraged perpetuals can lose the whole margin quickly.

## Credits

Built by Prafull Joshi. Method from Herd of Top Traders and its write-up of how one address is checked.
Liquidation-distance component from liqwatch. Data: Solana mainnet (public RPC), Jupiter Perps API, Binance public
candles. Fonts: Source Serif 4, IBM Plex Sans and IBM Plex Mono (SIL Open Font License).

This project was built with AI-assisted coding. Every figure in this README comes from a data file in this repository
and can be re-run.

## Licence

MIT. See [LICENSE](LICENSE).
