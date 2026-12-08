# Herd Jupiter: design

Written before any page. Every page and figure in this repository follows it.

## What it is

A static, read-only site about the traders on Jupiter Perps (Solana): how many wallets have ever
traded, which of them are open now, which pass the Herd of Top Traders screen, and which way they
lean in SOL, BTC and ETH. It is the Jupiter port of
[Herd of Top Traders](https://github.com/PrafullJ0shi/herd-of-top-traders), and it includes
[liqwatch](https://github.com/PrafullJ0shi/liqwatch) as its liquidation-distance component.
No backend, no keys, no wallet connection, no orders.

## Direction

The Herd research look: a technical report that happens to be public. A narrow column of serif
text, thin rules, numbers in a tabular sans, no ornament. A reader should see in ten seconds the
reading for each market and why, and in two minutes where every number came from.

Rules:

1. One accent colour. Everything else is ink, grey or paper.
2. Two reading typefaces, plus a mono face only for addresses and endpoints.
3. A fixed type scale and a fixed spacing scale (below).
4. No shadows, glows, gradients, emoji, rounded cards, card grids or taglines.
5. Every number on a page is read from a data file in `docs/data/` or from a public API at load
   time, and the page says which and when. Nothing is typed into the HTML by hand.
6. A negative or thin result is written in plain words. The meter is labelled paper and untested.
7. Wallets appear by short address only (`AhHd...EKQ7`).
8. Long and short are told apart by words, position and weight, never by red and green. Every
   page reads in greyscale.
9. A snapshot always shows its timestamp next to it. Live data says when it could not load.

## Colour

| Token | Light | Job |
| --- | --- | --- |
| `paper` | `#F6F2EA` | Page ground |
| `paper-2` | `#EDE7DA` | Table header band, bar track |
| `ink` | `#1B1A18` | Text, data marks, the short side of a bar |
| `muted` | `#5D5A53` | Secondary text, axes |
| `rule` | `#D2CBBC` | Hairlines |
| `accent` | `#A3123A` | Links, the long side of a bar, the reading |

## Type

| Role | Family | Size |
| --- | --- | --- |
| Title | Source Serif 4, 600 | 40 px (32 px under 640 px) |
| Section | Source Serif 4, 600 | 24 px |
| Body | Source Serif 4, 400 | 17 px, line height 1.55 |
| Tables, labels, figures | IBM Plex Sans, tabular figures | 13 px |
| Small label | IBM Plex Sans 500, upper case, .06em | 11 px |
| Addresses, endpoints | IBM Plex Mono | 13 px |

Scale: 11, 13, 17, 24, 32, 40. Inter, Roboto, Space Grotesk and Geist are not used.

## Spacing

8 px base. Steps: 4, 8, 16, 24, 40, 64. Hairlines 1 px. Reading column 44rem; tables may run to 64rem.

## Figures

- Long/short bars: one horizontal bar per market, accent for long, ink for short, the share
  printed in words beside it. No pies, no gauges.
- The liquidation map is a plain table of notional by distance band, per side.
- Charts are inline SVG drawn from the data files; no chart library.

## Pages

- `docs/index.html`: the herd (reading per market, universe, funnel, tiers, cascade risk, leaderboard).
- `docs/liq/`: liqwatch, the liquidation-distance tool, restyled to these tokens.
