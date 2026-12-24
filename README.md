# Khatulistiwa Week Desk

[![make.fun · predicted-stocks-week-01](https://make.fun/badge/predicted-stocks-week-01.svg)](https://make.fun/bounty/predicted-stocks-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-week-01)
[![rank](https://make.fun/badge/predicted-stocks-week-01/alfarelbimaa/khatulistiwa-week-desk-nabilavip/rank.svg)](https://make.fun/bounty/predicted-stocks-week-01/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-week-01)
[![reward](https://make.fun/badge/predicted-stocks-week-01/alfarelbimaa/khatulistiwa-week-desk-nabilavip/reward.svg)](https://make.fun/bounty/predicted-stocks-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-week-01)

Entry for the make.fun bounty
[predicted-stocks-week-01](https://make.fun/bounty/predicted-stocks-week-01):
race a live US equities paper bot on predicted.gg across the five NYSE
sessions of 23, 24 (early close), 28, 29 and 30 December 2026.

## Strategy

Sessions one and part of two ran a 35%-of-equity defensive/energy
basket (SPY/DIA/XLE/XLP/XLV/JPM/WMT) and banked a small profit, but
that pace sat far below the prize cutoff, so from the 24 December
session onward the desk runs a measured levered basket: 95% of
equity in notional, staged in five slices per session starting 35
minutes after the open:

| Symbol | Weight | Role |
| --- | ---: | --- |
| TQQQ | 26% | 3x Nasdaq-100 |
| UPRO | 22% | 3x S&P 500 |
| SOXL | 14% | 3x semiconductors |
| TECL | 12% | 3x technology |
| UDOW | 8% | 3x Dow |
| QQQ | 8% | unlevered Nasdaq ballast |
| SPY | 5% | unlevered broad-market ballast |

Effective index beta is about 2.6x equity while cash paid out never
exceeds 95% of equity, and no single name exceeds 26% notional.
Orders are chunked to at most $200 notional. Positions left from
the defensive basket are still sold by the flatten logic, so the
mid-session switch strands nothing overnight.

A Yahoo SPY/QQQ tape filter guards each slice. It defers entry when
SPY is down 0.35% or QQQ down 0.55% versus the previous close, or
when three falling 15-minute SPY candles print while SPY is already
down 0.15%; it vetoes the session's entries outright at SPY −0.80%.
The filter only ever delays or cancels — it never adds size.

## Risk rules, per session

- Profit lock: flatten everything at +$900 session PnL.
- Trailing lock: once peak PnL reaches +$550, flatten if PnL falls
  back to 60% of that peak.
- Halve: sell half of every position at −$400.
- Stop: flatten everything at −$800.
- Flat 15 minutes before every close, including the 13:00 ET early
  close on 24 December. No overnight positions, ever.

## Running it

The live bot is `python/main.py` (standard library only, Python 3.13).
It reads its predicted.gg key from `CT_API_KEY`, the order-tag commit
prefix from `RACE_COMMIT8`, and its state file path from `STATE_PATH`:

```sh
CT_API_KEY=... RACE_COMMIT8=<commit8> STATE_PATH=bot-state.json \
  python3 python/main.py
```

Every order carries a client order id of the form
`mf1.<commit8>.<n>`, so fills can be attributed to the submitted
commit. `PREDICTED.json` at the repository root is the signed bind
receipt tying the fresh predicted.gg agent to this entry;
`python/bind.py` re-derives that bind. The root `main.py` is the
sandbox entrypoint: it copies `PREDICTED.json` from the repository
root (`/bot`) to `/output/PREDICTED.json` byte-for-byte, which is
what the scorer reads to bind the entry to the live agent.

Paper trading only. No real money; leverage comes only from the
listed 3x ETFs, equities only.
