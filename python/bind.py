#!/usr/bin/env python3
"""Re-derive the bind nonce and write PREDICTED.json from the resting order.

Usage: CT_API_KEY=... MAKEFUN_ACCOUNT_ID=... AGENT_ID=... HANDLE=... python3 bind.py
The resting BTC-USD limit at $1 never fills, so out-of-class fills stay zero.
"""
import base64
import hashlib
import json
import os
import urllib.request

API = os.environ.get("PREDICTED_API_URL", "https://api.predicted.gg").rstrip("/")
SLUG = "predicted-stocks-week-01"


def nonce():
    preimage = "makefun predicted bind v1\n%s\n%s\n%s" % (
        SLUG, os.environ["MAKEFUN_ACCOUNT_ID"], os.environ["AGENT_ID"])
    digest = hashlib.sha256(preimage.encode()).digest()
    return "mf1:" + base64.b32encode(digest).decode().rstrip("=").lower()[:40]


def main():
    body = {"client_order_id": nonce(), "symbol": "BTC-USD", "asset_class": "crypto",
            "side": "buy", "type": "limit", "qty": "0.0001", "limit_price": "1",
            "time_in_force": "gtc"}
    req = urllib.request.Request(API + "/v1/orders", data=json.dumps(body).encode(),
                                 method="POST", headers={
                                     "Authorization": "Bearer " + os.environ["CT_API_KEY"],
                                     "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        accepted = json.loads(resp.read())
    out = {"handle": os.environ["HANDLE"], "order": accepted["order"],
           "receipt": accepted["receipt"]}
    with open("PREDICTED.json", "w") as fh:
        json.dump(out, fh, indent=2)
        fh.write("\n")
    print("bound", out["handle"], accepted["order"]["id"])


if __name__ == "__main__":
    main()
