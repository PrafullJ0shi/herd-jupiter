# Method

## Liquidation price

Positions loaded from a Solana wallet use the liquidation price that the Jupiter Perps API reports (`liquidationPriceUsd`). It includes the venue's own parameters and borrow fees, so liqwatch does not recompute it.

Hand-entered positions use the isolated-margin formula, with `qty = size / entry`:

- Long: `collateral + qty * (P - entry) = mmr * qty * P`, so `P_liq = (qty * entry - collateral) / (qty * (1 - mmr))`
- Short: `collateral + qty * (entry - P) = mmr * qty * P`, so `P_liq = (qty * entry + collateral) / (qty * (1 + mmr))`

`mmr` is the maintenance margin rate you enter. liqwatch has no venue's real parameters built in.

## Distance

`distance = (price - P_liq) / price` for a long and `(P_liq - price) / price` for a short. Zero or below means the price is already past liquidation.

## Touch probability

For a driftless geometric random walk with daily volatility `sigma`, the chance that price touches a level `L` from `P0` at any moment within `T` days is `2 * N(-|ln(L / P0)| / (sigma * sqrt(T)))` (reflection principle).

`sigma` is the root-mean-square of log returns over the last 24 hours of 5-minute CoinGecko prices, scaled to one day. It is refreshed at most every 15 minutes per market.

## Assumptions that can be wrong

- No drift, no jumps, constant volatility over the window.
- CoinGecko's index price is not Jupiter's mark price.
- The estimate says nothing about funding, fees or a partial liquidation.

## Data sources (all read-only, no key)

| Data | Source |
|---|---|
| Venue price, 24h range | `perps-api.jup.ag/v1/market-stats` |
| Open fee, borrow rates | `perps-api.jup.ag/v1/pool-info` |
| Wallet positions | `perps-api.jup.ag/v1/positions?walletAddress=...` |
| Price fallback | `lite-api.jup.ag/price/v3`, then CoinGecko `simple/price` |
| Volatility history | CoinGecko `coins/{id}/market_chart?days=1` |
