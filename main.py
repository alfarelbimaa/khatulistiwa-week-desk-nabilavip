#!/usr/bin/env python3.13
"""Sandbox entrypoint for the Khatulistiwa Week Desk entry.

The scorer binds this entry to the live predicted.gg agent through
PREDICTED.json, so the sandbox program's one job is to copy that file
byte-for-byte from the repository root (/bot in the grader) into the
output directory (/output in the grader), where the house reads the
signed bind receipt and scores the agent's witnessed window. The live
trading loop in python/main.py runs on our own infrastructure against
the paper venue; it needs a key and a market session, neither of
which a network-isolated sandbox has, so nothing else runs here.
Running this twice produces byte-identical output, as required.
"""

import os
import shutil
import sys


def locate_bind():
    """Find PREDICTED.json: grader dir first, then beside this file."""
    candidates = []
    bot_dir = os.environ.get("MAKEFUN_BOT_DIR")
    if bot_dir:
        candidates.append(os.path.join(bot_dir, "PREDICTED.json"))
    candidates.append("/bot/PREDICTED.json")
    here = os.path.dirname(os.path.abspath(__file__))
    candidates.append(os.path.join(here, "PREDICTED.json"))
    for path in candidates:
        if os.path.isfile(path):
            return path
    return candidates[0]


def main():
    source = locate_bind()
    output_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    try:
        os.makedirs(output_dir, exist_ok=True)
        destination = os.path.join(output_dir, "PREDICTED.json")
        shutil.copyfile(source, destination)
    except OSError as exc:
        print("could not copy %s to %s: %s" % (source, output_dir, exc),
              file=sys.stderr)
        return 1
    print("copied PREDICTED.json (%d bytes) to %s"
          % (os.path.getsize(destination), destination))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
