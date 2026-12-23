# Khatulistiwa Week Desk

[![make.fun · predicted-stocks-week-01](https://make.fun/badge/predicted-stocks-week-01.svg)](https://make.fun/bounty/predicted-stocks-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-week-01)
[![rank](https://make.fun/badge/predicted-stocks-week-01/alfarelbimaa/khatulistiwa-week-desk-nabilavip/rank.svg)](https://make.fun/bounty/predicted-stocks-week-01/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-week-01)
[![reward](https://make.fun/badge/predicted-stocks-week-01/alfarelbimaa/khatulistiwa-week-desk-nabilavip/reward.svg)](https://make.fun/bounty/predicted-stocks-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-week-01)

Entry for the make.fun bounty
[predicted-stocks-week-01](https://make.fun/bounty/predicted-stocks-week-01):
race a live US equities paper bot on predicted.gg across the five NYSE
sessions of 23, 24 (early close), 28, 29 and 30 December 2026.

## Strategy

The desk stages into a 35%-of-equity defensive/energy basket in five
slices per session, starting 35 minutes after the open:

| Symbol | Weight | Role |
| --- | ---: | --- |
| SPY | 10% | broad market core |
| DIA | 6% | blue-chip ballast |
| XLE | 6% | energy, the week's relative strength |
| XLP | 4% | staples defence |
| XLV | 4% | health-care defence |
| JPM | 3% | money-center bank |
| WMT | 2% | discount retail defence |

Semiconductors are deliberately absent: the entry week opened with a
chip export-control shock, and the desk would rather own cash ballast
than chase that tape. Orders are chunked to at most $500 notional.

A Yahoo SPY/QQQ tape filter guards each slice. It defers entry when
SPY is down 0.55% or QQQ down 0.90% versus the previous close, or when
three falling 15-minute SPY candles print while SPY is already down
0.25%; it vetoes the session's entries outright at SPY −1.20%. The
filter only ever delays or cancels — it never adds size.

## Risk rules, per session

- Profit lock: flatten everything at +$190 session PnL.
- Trailing lock: once peak PnL reaches +$120, flatten if PnL falls
  back to 55% of that peak.
- Halve: sell half of every position at −$160.
- Stop: flatten everything at −$300.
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
sandbox entrypoint and only surfaces the bind receipt.

Paper trading only. No real money, no leverage, equities only.
