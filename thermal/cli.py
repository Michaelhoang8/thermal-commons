"""Owned analytical worker; owner-pipe loss cancels and reaps its native process."""

import argparse
import os
from pathlib import Path
import threading
import sys

from .contracts import canonical, decode
from .engine import Cancelled, run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parameters", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--owned-parent", action="store_true")
    args = parser.parse_args()
    cancel = threading.Event()
    if args.owned_parent:

        def watch():
            while os.read(sys.stdin.fileno(), 1):
                pass
            cancel.set()

        threading.Thread(target=watch, daemon=True).start()
    try:
        result = run(decode(args.parameters), args.output, cancel)
        print(
            canonical({"run_id": result["run_id"], "state": "completed"}).decode(),
            flush=True,
        )
    except Cancelled as error:
        print(canonical({"state": "cancelled", "error": str(error)}).decode(), flush=True)
        raise SystemExit(2)


if __name__ == "__main__":
    main()
