# Khatulistiwa Week Desk

![make.fun](https://img.shields.io/badge/make.fun-predicted--stocks--week--01-blue)
![predicted.gg](https://img.shields.io/badge/predicted.gg-paper%20equities-green)
![Python](https://img.shields.io/badge/Python-3.13-yellow)

A five-session US equities paper-trading desk for the make.fun
**predicted-stocks-week-01** race on predicted.gg (agent
`khatulistiwa-week-desk`), scored by annualized MPPM(gamma = 10) over the
NYSE sessions of 2026-12-23, 24 (early close), 28, 29 and 30.

## Strategy

- **Exposure 35% of equity** in a defensive/energy basket — SPY 10%, DIA 6%,
  XLE 6%, XLP 4%, XLV 4%, JPM 3%, WMT 2% — staged in five slices per session
  starting 35 minutes after the open. Semiconductors are deliberately absent
  after the chip export-control shock; energy is kept while crude is bid.
- **Why this size:** a prior one-session run at ~6.5% exposure made $0.12
  against a ~$17/day risk-free hurdle (MPPM below par), while the paid cutoff
  needed roughly $319 in a single session. Over five splits, steady session
  gains of $150–190 are the target; 35% exposure reaches that on a ~+0.5%
  basket session without leverage or single-name lottery risk.
- **Per-session rails:** profit lock at +$190, trailing lock once a session
  peaks above +$120 (bank it if P&L falls back to 55% of peak), halve at
  −$160, full stop at −$300, and flat 15 minutes before every close —
  including the 13:00 ET Christmas Eve early close.
- **Tape/news filter (timing only):** if SPY is down more than 0.55% on the
  day, QQQ more than 0.9%, or SPY's last three 15-minute closes step down
  into weakness, the next slice is deferred 15 minutes; a SPY slide past
  −1.2% vetoes new entries for the session. Bad news never enlarges a slice.

## Layout

- `main.py` — sandbox entrypoint; copies `PREDICTED.json` to `/output/`.
- `python/main.py` — the live desk (runs on the entrant's own machine).
- `python/bind.py` — re-derives the bind nonce and writes `PREDICTED.json`.
- `PREDICTED.json` — bind-by-receipt for agent `khatulistiwa-week-desk`.

Every race order is tagged `mf1.<commit8>.<n>`; fills are equities only.
No secrets are committed; the live desk reads `CT_API_KEY` and
`RACE_COMMIT8` from its environment.

MIT licensed.
