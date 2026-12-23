#!/usr/bin/env python3
"""Khatulistiwa Week Desk — live bot for predicted-stocks-week-01.

Five NYSE sessions (2026-12-23, 24 early close, 28, 29, 30). Each session the
desk stages into a 35%-of-equity defensive/energy basket in five slices,
locks profit per session, cuts a losing session early, and goes flat before
every close. Chart/news context is a timing filter only: a broad-market
slide defers or vetoes new slices, it never enlarges them.

Sizing rationale: the one-session predecessor ran ~6.5% exposure and made
$0.12 against a ~$17/day risk-free hurdle (MPPM -0.0425); the paid cutoff
needed roughly $319 in that session. Spread over five splits, a steady
+$150..190 session is the useful target, which needs real exposure: at 35%
the basket must move about +0.5% in a session to bank the lock, while a
-0.85% basket slide hits the session stop near -$300. No leverage, no
single-name lottery, semis avoided after the chip export-control shock.
"""
import json
import os
import time
import urllib.error
import urllib.request
from datetime import datetime, time as dtime, timedelta
from zoneinfo import ZoneInfo

API = os.environ.get("PREDICTED_API_URL", "https://api.predicted.gg").rstrip("/")
KEY = os.environ["CT_API_KEY"]
COMMIT8 = os.environ["RACE_COMMIT8"]
STATE_PATH = os.environ.get("STATE_PATH", "bot-state.json")
ET = ZoneInfo("America/New_York")

# symbol -> fraction of equity at full deployment (sums to 0.35)
BASKET = {"SPY": 0.10, "DIA": 0.06, "XLE": 0.06, "XLP": 0.04,
          "XLV": 0.04, "JPM": 0.03, "WMT": 0.02}
SLICE_OFFSETS_MIN = [35, 60, 85, 110, 135]   # minutes after the open
CHUNK_USD = 500.0                            # per-order notional ceiling
LOCK_GAIN = 190.0                            # bank the session here
TRAIL_ARM, TRAIL_KEEP = 120.0, 0.55          # trailing profit lock
HALVE_LOSS, STOP_LOSS = -160.0, -300.0       # session loss rails
FLATTEN_BEFORE_CLOSE_MIN = 15
# session date (ET) -> regular close; Dec 24 is the 13:00 early close,
# Dec 25-27 the market is shut for Christmas/weekend.
SESSIONS = {"2026-12-23": dtime(16, 0), "2026-12-24": dtime(13, 0),
            "2026-12-28": dtime(16, 0), "2026-12-29": dtime(16, 0),
            "2026-12-30": dtime(16, 0)}


def log(msg):
    print(datetime.now(ET).isoformat(timespec="seconds"), msg, flush=True)


def call(method, route, payload=None):
    data = None if payload is None else json.dumps(payload).encode()
    req = urllib.request.Request(API + route, data=data, method=method, headers={
        "Authorization": "Bearer " + KEY, "Content-Type": "application/json",
        "Accept": "application/json", "User-Agent": "khatulistiwa-week/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=45) as resp:
            return resp.status, json.loads(resp.read().decode() or "{}")
    except urllib.error.HTTPError as err:
        try:
            return err.code, json.loads(err.read().decode() or "{}")
        except Exception:
            return err.code, {}


class Desk:
    def __init__(self):
        self.state = {"seq": 0, "sessions": {}}
        if os.path.exists(STATE_PATH):
            with open(STATE_PATH) as fh:
                self.state = json.load(fh)
        self._tape_cache = (0.0, None)

    def save(self):
        tmp = STATE_PATH + ".tmp"
        with open(tmp, "w") as fh:
            json.dump(self.state, fh, indent=1)
        os.replace(tmp, STATE_PATH)

    def session(self, day):
        return self.state["sessions"].setdefault(day, {
            "slices_done": [], "defers": {}, "baseline": None, "peak_pnl": 0.0,
            "halved": False, "closed_out": False, "vetoed": False})

    # ---- venue reads -------------------------------------------------
    def equity(self):
        _, acct = call("GET", "/v1/account")
        return float(acct["equity"]), float(acct.get("cash", 0))

    def positions(self):
        _, body = call("GET", "/v1/positions")
        rows = body.get("positions") or body.get("items") or []
        return {r["symbol"]: r for r in rows
                if r.get("asset_class") == "stock" and abs(float(r.get("qty", 0))) > 0}

    # ---- order plumbing ----------------------------------------------
    def send(self, symbol, side, notional=None, qty=None):
        """One tagged market order; shrink and retry on a venue refusal."""
        size = notional
        for _ in range(4):
            self.state["seq"] += 1
            tag = "mf1.%s.%d" % (COMMIT8, self.state["seq"])
            body = {"client_order_id": tag, "symbol": symbol, "asset_class": "stock",
                    "side": side, "type": "market", "time_in_force": "day"}
            if qty is not None:
                body["qty"] = ("%.9f" % qty).rstrip("0").rstrip(".")
            else:
                body["notional"] = "%.2f" % size
            status, resp = call("POST", "/v1/orders", body)
            self.save()
            if status in (200, 201, 202):
                order = resp.get("order") or resp
                time.sleep(3)
                _, check = call("GET", "/v1/orders/" + order["id"])
                got = check.get("order") or check
                log("order %s %s %s -> %s filled_qty=%s" % (
                    tag, side, symbol, got.get("status"), got.get("filled_qty")))
                return True
            log("refused %s %s %s http=%s %s" % (tag, side, symbol, status,
                                                 json.dumps(resp)[:220]))
            if qty is not None or size is None or size <= 30:
                return False
            size = round(size / 2, 2)
        return False

    def buy_slice(self, symbol, dollars):
        left = dollars
        while left >= 25:
            chunk = min(CHUNK_USD, left)
            if not self.send(symbol, "buy", notional=chunk):
                return False
            left -= chunk
        return True

    def sell_fraction(self, fraction):
        for symbol, pos in sorted(self.positions().items()):
            if symbol not in BASKET:
                continue
            qty = abs(float(pos["qty"])) * fraction
            if qty > 0:
                self.send(symbol, "sell", qty=qty)

    # ---- external tape filter ----------------------------------------
    def tape(self):
        """SPY/QQQ day change % and SPY 15m closes from Yahoo; None on failure."""
        stamp, cached = self._tape_cache
        if time.time() - stamp < 300:
            return cached
        out = {}
        try:
            for sym in ("SPY", "QQQ"):
                url = ("https://query1.finance.yahoo.com/v8/finance/chart/%s"
                       "?interval=15m&range=1d" % sym)
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=20) as resp:
                    result = json.loads(resp.read())["chart"]["result"][0]
                out[sym] = float(result["meta"]["regularMarketChangePercent"])
                if sym == "SPY":
                    closes = result["indicators"]["quote"][0]["close"]
                    out["closes"] = [c for c in closes if c]
        except Exception as err:  # filter must never block the desk
            log("tape unavailable: %r" % (err,))
            out = None
        self._tape_cache = (time.time(), out)
        return out

    def entry_blocked(self, sess, slice_idx):
        """Return 'veto', 'defer' or None from the broad-market tape."""
        tape = self.tape()
        if not tape:
            return None
        spy, qqq = tape.get("SPY", 0.0), tape.get("QQQ", 0.0)
        if spy <= -1.2:
            return "veto"
        closes = tape.get("closes") or []
        falling = len(closes) >= 3 and closes[-1] < closes[-2] < closes[-3]
        if spy <= -0.55 or qqq <= -0.9 or (falling and spy < -0.25):
            used = sess["defers"].get(str(slice_idx), 0)
            if used >= 3:
                return "veto" if spy <= -0.8 else None
            sess["defers"][str(slice_idx)] = used + 1
            log("defer slice %d: SPY %.2f%% QQQ %.2f%% falling=%s" % (slice_idx, spy, qqq, falling))
            return "defer"
        return None

    # ---- one session tick ---------------------------------------------
    def tick(self, now):
        day = now.date().isoformat()
        close_t = SESSIONS.get(day)
        if close_t is None:
            return 240
        open_dt = datetime.combine(now.date(), dtime(9, 30), ET)
        close_dt = datetime.combine(now.date(), close_t, ET)
        if now < open_dt - timedelta(minutes=10) or now > close_dt + timedelta(minutes=20):
            return 240
        sess = self.session(day)
        equity, cash = self.equity()
        if sess["baseline"] is None and now < open_dt + timedelta(minutes=30):
            sess["baseline"] = equity
            self.save()
        baseline = sess["baseline"] or equity
        pnl = equity - baseline
        sess["peak_pnl"] = max(sess["peak_pnl"], pnl)
        held = self.positions()
        log("tick %s equity=%.2f cash=%.2f session_pnl=%.2f peak=%.2f held=%s slices=%s" % (
            day, equity, cash, pnl, sess["peak_pnl"], sorted(held), sess["slices_done"]))

        if held and not sess["closed_out"]:
            reason = None
            if now >= close_dt - timedelta(minutes=FLATTEN_BEFORE_CLOSE_MIN):
                reason = "pre-close flatten"
            elif pnl >= LOCK_GAIN:
                reason = "profit lock %.2f" % pnl
            elif sess["peak_pnl"] >= TRAIL_ARM and pnl <= sess["peak_pnl"] * TRAIL_KEEP:
                reason = "trailing lock peak=%.2f pnl=%.2f" % (sess["peak_pnl"], pnl)
            elif pnl <= STOP_LOSS:
                reason = "session stop %.2f" % pnl
            if reason:
                log("closing session book: " + reason)
                self.sell_fraction(1.0)
                sess["closed_out"] = True
                self.save()
                return 60
            if pnl <= HALVE_LOSS and not sess["halved"]:
                log("halving book at session pnl %.2f" % pnl)
                self.sell_fraction(0.5)
                sess["halved"] = True
                self.save()
                return 60

        if sess["closed_out"] or sess["vetoed"] or now >= close_dt - timedelta(minutes=45):
            return 60
        for idx, offset in enumerate(SLICE_OFFSETS_MIN):
            if idx in sess["slices_done"]:
                continue
            due = open_dt + timedelta(minutes=offset + 15 * sess["defers"].get(str(idx), 0))
            if now < due:
                break
            verdict = self.entry_blocked(sess, idx)
            self.save()
            if verdict == "veto":
                sess["vetoed"] = True
                self.save()
                log("news/tape veto: no further entries today (SPY slide)")
                break
            if verdict == "defer":
                break
            per_slice = 1.0 / len(SLICE_OFFSETS_MIN)
            for symbol, weight in BASKET.items():
                self.buy_slice(symbol, equity * weight * per_slice)
            sess["slices_done"].append(idx)
            self.save()
            log("slice %d deployed (target %.0f%% of equity)" % (
                idx, 100 * sum(BASKET.values()) * per_slice * len(sess["slices_done"])))
            break
        return 45


def main():
    desk = Desk()
    log("khatulistiwa week desk live commit8=%s basket=%s" % (COMMIT8, BASKET))
    while True:
        try:
            wait = desk.tick(datetime.now(ET))
        except Exception as err:
            log("tick error: %r" % (err,))
            wait = 60
        time.sleep(wait)


if __name__ == "__main__":
    main()
