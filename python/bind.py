#!/usr/bin/env python3.13
"""Re-derive the predicted.gg bind receipt and write PREDICTED.json.

The bind ties this make.fun entry to one fresh predicted.gg agent: a
resting limit order whose client_order_id is a nonce derived from the
competition slug, the make.fun account id and the agent id. Anyone can
recompute the nonce from those three public values and match it to the
order in PREDICTED.json, which is the point — the receipt is signed by
the venue, and the nonce proves the order was placed for this entry.

Usage (the agent key never leaves the environment):

    MAKEFUN_ACCOUNT_ID=... CT_API_KEY=... \
      python3 python/bind.py <agent_id> <handle> [output_path]
"""

import base64
import hashlib
import json
import os
import sys
import urllib.request

API_BASE = "https://api.predicted.gg"
COMPETITION_SLUG = "predicted-stocks-week-01"


def bind_nonce(account_id, agent_id):
    preimage = "makefun predicted bind v1\n%s\n%s\n%s" % (
        COMPETITION_SLUG, account_id, agent_id)
    digest = hashlib.sha256(preimage.encode()).digest()
    return "mf1:" + base64.b32encode(digest).decode().rstrip("=").lower()[:40]


def place_bind_order(api_key, nonce):
    payload = {
        "client_order_id": nonce,
        "symbol": "BTC-USD",
        "asset_class": "crypto",
        "side": "buy",
        "type": "limit",
        "qty": "0.0001",
        "limit_price": "1",
        "time_in_force": "gtc",
    }
    request = urllib.request.Request(
        API_BASE + "/v1/orders",
        data=json.dumps(payload).encode(),
        method="POST",
        headers={
            "User-Agent": "khatulistiwa-week/1.0",
            "Accept": "application/json",
            "Content-Type": "application/json",
            "Authorization": "Bearer " + api_key,
        },
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.loads(response.read().decode())


def main(argv):
    if len(argv) < 3:
        print(__doc__)
        return 2
    agent_id, handle = argv[1], argv[2]
    output_path = argv[3] if len(argv) > 3 else "PREDICTED.json"
    nonce = bind_nonce(os.environ["MAKEFUN_ACCOUNT_ID"], agent_id)
    accepted = place_bind_order(os.environ["CT_API_KEY"], nonce)
    document = {
        "handle": handle,
        "order": accepted["order"],
        "receipt": accepted["receipt"],
    }
    with open(output_path, "w", encoding="utf-8") as handle_out:
        json.dump(document, handle_out, indent=2)
        handle_out.write("\n")
    print("bound", handle, "order", accepted["order"].get("id"),
          accepted["order"].get("status"), "->", output_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
