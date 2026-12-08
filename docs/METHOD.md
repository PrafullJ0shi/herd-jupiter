# Method

Every threshold here is in `pipeline/screen.py` and `pipeline/analyse.py`. The screen is Herd of Top Traders'
(`app/quality.py`, `research/audit/model.py` in that repository) with the Jupiter changes marked **Jupiter**.

## 1. Universe

- Program: Jupiter Perpetuals, `PERPHjGBqRHArX4DySjwM6UJHiR3sWAatqfdBS2qQJu`.
- Accounts: `Position`, 216 bytes, discriminator `aabc8fe47a40f7d0` (`sha256("account:Position")[:8]`).
- Layout used (byte offsets): owner 8, pool 40, custody 72, collateral custody 104, open time 136 (i64), update time 144
  (i64), side 152 (1 long, 2 short), entry price 153 (u64, 6 decimals), size USD 161, collateral USD 169, realised PnL
  177 (i64). Checked against `perps-api.jup.ag/v1/positions` for a live position: entry, size and collateral matched.
- Market: the custody account's mint (SOL, wrapped BTC, ETH).
- A closed position keeps its account with size zero and realised PnL reset, so accounts give every wallet that has
  ever traded and each account's last-update time, but not historical PnL.
- Off-curve owners (program-derived addresses) are left out of the trade reads.

## 2. Trades and positions

- Open positions with Jupiter's liquidation price and PnL after fees: `GET /v1/positions?walletAddress=`.
- Trades: `GET /v1/trades?walletAddress=&createdAtAfter=` (Increase and Decrease, liquidations are Decrease rows with
  order type `Liquidation`). `pnl` is before fees, so net PnL per trade is `pnl - fee`. Reads stop at 5,000 trades.

## 3. Screen

| Stage | Rule |
|---|---|
| A | Equity at least $2,000. **Jupiter:** open collateral plus open PnL after fees; with nothing open, the largest collateral posted in one trade in the window |
| B | 30-day gain above zero: realised net PnL plus open PnL |
| C hard | Over 1,000 trades a day (or over 5,000 in 30 days, where the read stops); wash (volume over 30 x equity at under 1 bp of net PnL per dollar); median hold under 10 minutes over at least 10 round trips; hedger (opposite legs in one market with a notional ratio of 0.5 to 2, or net/gross under 0.15 across two or more legs); scheduled bot (hour-of-day entropy at most 0.15 or one hour over 70% of trades, over at least 5 active days, with 40+ trades) |
| Strict | At least 5 round trips and 5 active days (**Jupiter**, Herd used 12 buckets and 7 days); best hour at most 50% of gross profit; at most 100 trades a day; with 40+ trades: a quiet stretch of at least 4 hours, gap CV at least 0.9, at most 35% repeated identical sizes. **Jupiter:** no deposit/withdrawal test |
| Probable | Human probability at least 0.60 (log-odds: trades per day, quiet stretch, timing, sizes), quality at least 0.25, realised PnL above zero |

Quality = (0.4 x min(Sharpe, 3)/3 + 0.3 x green-day share + 0.2 x min(PF, 5)/5 + 0.1 x min(buckets, 50)/50) x
credibility x concentration, where credibility = sqrt(min(1, buckets/12)) x sqrt(min(1, active days/7)) shrinks small
samples, and concentration penalises a best hour above half the profit. Sharpe is on daily net PnL.

Persistent: net PnL above zero in both halves of the 30-day window. Wallets that stop trading stay in the results file
with their verdict (no survivorship filter).

## 4. Meter

Each input is in [-1, +1]; an input with too little data is left out. Score = 100 x mean, x0.75 when the standard
deviation of hourly returns over the last 24 hours is above 1.5 x its 7-day level. BUY at +30 or above, SELL at -30 or
below.

| Input | Value | Needs |
|---|---|---|
| Screened traders by count | (long - short) / (long + short) wallets | 8 holders |
| Screened traders by size | same on notional | 8 holders |
| Persistent traders by count | | 5 holders |
| Every open wallet by count, by size | | |
| $50k+ collateral wallets by size | | 5 wallets |
| Wallets open in 2+ markets by size | | 5 wallets |
| Fresh entries in the last hour (at least $100) | notional lean | 3 wallets |
| Screened traders' fresh entries in the last 24 h | notional lean | 3 wallets |
| Liquidations in the last 24 h | (short USD - long USD) / sum | 3 liquidations |
| Notional within 5% of liquidation | (short - long) / sum | |
| Trend 1 h, 4 h, 24 h | log return / (2 x hourly sigma x sqrt(hours)), clipped | Binance 1h candles |

Trade plan for BUY or SELL: entry at the Jupiter price, stop 3 x ATR(14) on 1-hour candles (1R), TP1 2R, TP2 4R,
48-hour time stop. Each BUY or SELL is written to `docs/data/calls.json` with the SHA-256 of the call.

## 5. Views of the open book

Size tiers by open collateral (under $2k, $2k to $10k, $10k to $50k, $50k and up); wallets open in two or more markets;
concentration (top 1% and 10% share of open notional, wallets holding half, inverse Herfindahl); fresh entries; new
wallets (every position account created in the 24 hours before the chain read, from each account's oldest signature);
the ghost book (closed accounts by last-update age); squeeze risk (open notional by distance band to Jupiter's
liquidation price).
