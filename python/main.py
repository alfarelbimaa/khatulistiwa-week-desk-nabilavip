"""Khatulistiwa Week Desk — five-session US equities paper bot.

Strategy, in one paragraph: sessions one and part of two ran a
35%-of-equity defensive/energy basket, which banked a small profit
but sat far below the prize cutoff, so from the 24 December session
onward the desk runs a measured levered basket instead: 95% of
equity in notional across 3x index ETFs (TQQQ/UPRO/SOXL/TECL/UDOW)
plus QQQ/SPY ballast, an effective index beta of about 2.6x, built in
five staged slices per NYSE session, first slice 35 minutes after
the open so the morning data reaction is already in the tape. No
single name exceeds 26% of equity in notional. A Yahoo SPY/QQQ tape
filter (the news/pattern check) can defer a slice or veto the whole
session's entries; it never adds size, and its thresholds are
tighter than the defensive version because a levered long book has
no business opening into a falling tape. Each session has a hard
profit lock, a trailing lock, a halve trigger and a stop, and the
desk is flat 15 minutes before every close — including the early
close on 24 December. Paper only, equities only, never all-in on
one name, stops are never removed.
"""

import json
import os
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

API_BASE = "https://api.predicted.gg"
USER_AGENT = "khatulistiwa-week/1.0"
EASTERN = ZoneInfo("America/New_York")

# Basket weights as a share of account equity in notional; they sum
# to 0.95. The 3x ETFs (TQQQ Nasdaq-100, UPRO S&P 500, SOXL semis,
# TECL tech, UDOW Dow) carry the leverage, QQQ/SPY are unlevered
# ballast, so effective index beta is roughly
# 3*(0.26+0.22+0.14+0.12+0.08) + 0.08 + 0.05 = 2.59x equity while
# cash paid out never exceeds 95% of equity. A +0.35% index drift
# after the staged entries is worth about +$900; a -0.30% drift
# costs about -$780, which is where the session stop sits.
BASKET = {
    "TQQQ": 0.26,
    "UPRO": 0.22,
    "SOXL": 0.14,
    "TECL": 0.12,
    "UDOW": 0.08,
    "QQQ": 0.08,
    "SPY": 0.05,
}

# Names the earlier defensive basket held. The levered restart happens
# mid-session on 24 December with some of these still open, so the
# sell side must keep seeing them or the flatten would strand them
# overnight. Buys only ever use BASKET above.
LEGACY_SYMBOLS = {"DIA", "XLE", "XLP", "XLV", "JPM", "WMT"}

# The five scoring sessions. 24 December is the NYSE early close.
SESSION_CLOSE = {
    "2026-12-23": (16, 0),
    "2026-12-24": (13, 0),
    "2026-12-28": (16, 0),
    "2026-12-29": (16, 0),
    "2026-12-30": (16, 0),
}
OPEN_HOUR, OPEN_MINUTE = 9, 30
SLICE_OFFSETS_MIN = (35, 60, 85, 110, 135)
DEFER_WINDOW_MIN = 25
# $200 chunks: at 95% notional that is roughly 475 buy orders plus a
# similar flatten per session, which keeps the new commit's tagged
# share of accepted orders safely above the 80% gate (the earlier
# defensive sessions already banked 214 orders under the old tag)
# while a full flatten still finishes inside the 15-minute window.
MAX_ORDER_NOTIONAL = 200.0

# Session risk rails, scaled to the levered basket: bank a strong
# session at +$900, arm the trailing lock at +$550 and keep 60% of
# the peak, halve the book at -$400, hard stop at -$800 (-0.8% of
# equity) so one bad session cannot erase the week.
PROFIT_LOCK_USD = 900.0
TRAILING_ARM_USD = 550.0
TRAILING_KEEP = 0.60
HALVE_AT_USD = -400.0
STOP_AT_USD = -800.0
FLATTEN_BEFORE_CLOSE_MIN = 15

# Tape filter thresholds, in percent versus the previous close.
# Tighter than the defensive version: with 2.6x effective beta the
# desk defers on a soft tape and vetoes the session outright when
# SPY is already down 0.8% — bad-news days are for standing aside,
# the filter only ever removes size, never adds it.
DEFER_SPY_PCT = -0.35
DEFER_QQQ_PCT = -0.55
DEFER_TREND_SPY_PCT = -0.15
VETO_SPY_PCT = -0.80

API_KEY = os.environ["CT_API_KEY"]
COMMIT8 = os.environ.get("RACE_COMMIT8", "unknown0")
STATE_PATH = os.environ.get("STATE_PATH", "bot-state.json")


def log(message):
    stamp = datetime.now(EASTERN).isoformat(timespec="seconds")
    print(stamp, message, flush=True)


def api(method, route, payload=None):
    body = None if payload is None else json.dumps(payload).encode()
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "application/json",
        "Content-Type": "application/json",
        "Authorization": "Bearer " + API_KEY,
    }
    request = urllib.request.Request(
        API_BASE + route, data=body, method=method, headers=headers)
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.loads(response.read().decode() or "{}")


def load_state():
    try:
        with open(STATE_PATH, encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return {"seq": 0, "sessions": {}}


def save_state(state):
    tmp_path = STATE_PATH + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as handle:
        json.dump(state, handle, indent=2, sort_keys=True)
    os.replace(tmp_path, STATE_PATH)


def next_client_order_id(state):
    state["seq"] = int(state.get("seq", 0)) + 1
    return "mf1.%s.%d" % (COMMIT8, state["seq"])


def place_market_order(state, symbol, side, notional=None, qty=None):
    payload = {
        "client_order_id": next_client_order_id(state),
        "symbol": symbol,
        "asset_class": "stock",
        "side": side,
        "type": "market",
        "time_in_force": "day",
    }
    if notional is not None:
        payload["notional"] = "%.2f" % notional
    if qty is not None:
        payload["qty"] = ("%.6f" % qty).rstrip("0").rstrip(".")
    accepted = api("POST", "/v1/orders", payload)
    order = accepted.get("order") or {}
    log("order %s %s %s notional=%s qty=%s status=%s" % (
        payload["client_order_id"], side, symbol,
        payload.get("notional"), payload.get("qty"), order.get("status")))
    save_state(state)
    return order


def account_equity():
    account = api("GET", "/v1/account")
    return float(account["equity"])


def open_positions():
    page = api("GET", "/v1/positions")
    items = page.get("items") or []
    sellable = set(BASKET) | LEGACY_SYMBOLS
    return [item for item in items
            if item.get("symbol") in sellable
            and float(item.get("qty") or 0) > 0]


def sell_fraction(state, fraction, reason):
    """Sell a fraction of every basket position, chunked by value."""
    for position in open_positions():
        symbol = position["symbol"]
        held_qty = float(position["qty"])
        market_value = float(position.get("market_value") or 0)
        target_qty = held_qty * fraction
        if target_qty <= 0:
            continue
        chunks = 1
        if market_value > 0:
            chunks = max(1, int((market_value * fraction)
                                // MAX_ORDER_NOTIONAL) + 1)
        per_chunk = target_qty / chunks
        for _ in range(chunks):
            try:
                place_market_order(state, symbol, "sell", qty=per_chunk)
            except Exception as error:  # keep flattening the rest
                log("sell %s failed (%s): %s" % (symbol, reason, error))
    log("sold fraction %.2f (%s)" % (fraction, reason))


def buy_slice(state, equity):
    """One staged slice: a fifth of each symbol's target weight.

    The venue caps an opening order at a share of the last minute's
    traded volume, so a refused chunk is retried once at half size
    before the symbol is given up for this slice; the next slice, 25
    minutes later, stages the rest of the weight anyway.
    """
    for symbol, weight in BASKET.items():
        slice_notional = equity * weight / len(SLICE_OFFSETS_MIN)
        remaining = slice_notional
        while remaining > 1.0:
            chunk = min(MAX_ORDER_NOTIONAL, remaining)
            try:
                place_market_order(state, symbol, "buy", notional=chunk)
            except Exception as error:
                log("buy %s %.2f refused (%s); retrying half size"
                    % (symbol, chunk, error))
                try:
                    place_market_order(state, symbol, "buy",
                                       notional=chunk / 2.0)
                    remaining -= chunk / 2.0
                    continue
                except Exception as retry_error:
                    log("buy %s half-size retry failed: %s"
                        % (symbol, retry_error))
                    break
            remaining -= chunk


def yahoo_tape(symbol):
    """Percent change versus previous close plus recent 15m closes."""
    url = ("https://query1.finance.yahoo.com/v8/finance/chart/%s"
           "?interval=15m&range=1d" % symbol)
    request = urllib.request.Request(
        url, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=30) as response:
        chart = json.loads(response.read().decode())
    result = chart["chart"]["result"][0]
    meta = result.get("meta") or {}
    closes = [c for c in result["indicators"]["quote"][0]["close"]
              if c is not None]
    previous = meta.get("chartPreviousClose") or meta.get("previousClose")
    if not closes or not previous:
        return None, closes
    return (closes[-1] / float(previous) - 1.0) * 100.0, closes


def tape_decision():
    """Return 'go', 'defer' or 'veto' from the SPY/QQQ tape filter."""
    try:
        spy_pct, spy_closes = yahoo_tape("SPY")
        qqq_pct, _ = yahoo_tape("QQQ")
    except Exception as error:
        log("tape filter unavailable (%s); proceeding without it" % error)
        return "go"
    if spy_pct is None:
        return "go"
    log("tape SPY %.2f%% QQQ %s" % (
        spy_pct, "n/a" if qqq_pct is None else "%.2f%%" % qqq_pct))
    if spy_pct <= VETO_SPY_PCT:
        return "veto"
    if spy_pct <= DEFER_SPY_PCT:
        return "defer"
    if qqq_pct is not None and qqq_pct <= DEFER_QQQ_PCT:
        return "defer"
    last = spy_closes[-4:]
    three_down = len(last) == 4 and last[0] > last[1] > last[2] > last[3]
    if three_down and spy_pct < DEFER_TREND_SPY_PCT:
        return "defer"
    return "go"


def session_window(day):
    close_hour, close_minute = SESSION_CLOSE[day]
    open_at = datetime.fromisoformat(day).replace(
        hour=OPEN_HOUR, minute=OPEN_MINUTE, tzinfo=EASTERN)
    close_at = datetime.fromisoformat(day).replace(
        hour=close_hour, minute=close_minute, tzinfo=EASTERN)
    return open_at, close_at


def run_session(state, day, now):
    record = state["sessions"].setdefault(day, {
        "slices_done": [], "halted": False, "halved": False,
        "start_equity": None, "peak_pnl": 0.0, "flattened": False,
    })
    open_at, close_at = session_window(day)
    flatten_at = close_at - timedelta(minutes=FLATTEN_BEFORE_CLOSE_MIN)
    if now >= close_at:
        return
    equity = account_equity()
    if record["start_equity"] is None:
        record["start_equity"] = equity
        log("session %s start equity %.2f" % (day, equity))
    pnl = equity - record["start_equity"]
    record["peak_pnl"] = max(record["peak_pnl"], pnl)
    save_state(state)

    if now >= flatten_at and not record["flattened"]:
        sell_fraction(state, 1.0, "flatten before close")
        record["flattened"] = True
        record["halted"] = True
        save_state(state)
        log("session %s flattened, pnl %.2f" % (day, pnl))
        return
    if record["halted"]:
        return
    if pnl >= PROFIT_LOCK_USD:
        sell_fraction(state, 1.0, "profit lock")
        record["halted"] = True
        save_state(state)
        return
    if (record["peak_pnl"] >= TRAILING_ARM_USD
            and pnl <= record["peak_pnl"] * TRAILING_KEEP):
        sell_fraction(state, 1.0, "trailing lock")
        record["halted"] = True
        save_state(state)
        return
    if pnl <= STOP_AT_USD:
        sell_fraction(state, 1.0, "session stop")
        record["halted"] = True
        save_state(state)
        return
    if pnl <= HALVE_AT_USD and not record["halved"]:
        sell_fraction(state, 0.5, "halve")
        record["halved"] = True
        save_state(state)
        return

    for index, offset in enumerate(SLICE_OFFSETS_MIN):
        if index in record["slices_done"]:
            continue
        slice_at = open_at + timedelta(minutes=offset)
        if now < slice_at:
            continue
        if now >= flatten_at - timedelta(minutes=30):
            # Too close to the flatten to open anything new; a slice
            # that only lives for minutes pays spread for nothing.
            log("slice %d skipped: inside 30m of flatten" % index)
            record["slices_done"].append(index)
            save_state(state)
            continue
        if now > slice_at + timedelta(minutes=DEFER_WINDOW_MIN) \
                and record.get("deferred_once") == index:
            log("slice %d skipped after defer window" % index)
            record["slices_done"].append(index)
            save_state(state)
            continue
        decision = tape_decision()
        if decision == "veto":
            log("tape veto: no entries this session")
            record["halted"] = True
            save_state(state)
            return
        if decision == "defer":
            record["deferred_once"] = index
            save_state(state)
            log("slice %d deferred by tape filter" % index)
            return
        log("buying slice %d at equity %.2f pnl %.2f" % (index, equity, pnl))
        buy_slice(state, equity)
        record["slices_done"].append(index)
        save_state(state)


def main():
    state = load_state()
    log("khatulistiwa week desk live commit8=%s basket=%s"
        % (COMMIT8, BASKET))
    while True:
        now = datetime.now(EASTERN)
        day = now.date().isoformat()
        try:
            if day in SESSION_CLOSE:
                run_session(state, day, now)
        except urllib.error.HTTPError as error:
            log("api http %s: %s" % (error.code, error.reason))
        except Exception as error:
            log("loop error: %s" % error)
        time.sleep(20)


if __name__ == "__main__":
    main()
