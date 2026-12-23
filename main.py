#!/usr/bin/env python3.13
"""Sandbox entrypoint for the Khatulistiwa Week Desk entry.

The live trading loop lives in python/main.py and runs against the
predicted.gg paper venue; it needs a key and a market session, neither
of which a sandbox has. What the sandbox can verify is the bind: this
entrypoint reads PREDICTED.json beside it and prints the bound agent
handle plus the resting bind order's id and status, nothing else.
"""

import json
import os
import sys


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    bind_path = os.path.join(here, "PREDICTED.json")
    with open(bind_path, encoding="utf-8") as handle:
        bind = json.load(handle)
    order = bind.get("order") or {}
    summary = {
        "handle": bind.get("handle"),
        "bind_order_id": order.get("id"),
        "bind_order_status": order.get("status"),
        "agent_id": order.get("agent_id"),
    }
    json.dump(summary, sys.stdout, indent=2, sort_keys=True)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
