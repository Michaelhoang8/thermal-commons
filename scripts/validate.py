"""Retain actual bounded local checks; no local browser automation."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ruff", default="ruff")
    parser.add_argument("--native", action="store_true")
    args = parser.parse_args()
    ruff = shutil.which(args.ruff) or args.ruff
    checks = [
        [ruff, "check", "thermal", "scripts", "tests/test_energy.py", "serve.py"],
        [ruff, "format", "--check", "thermal", "scripts", "tests/test_energy.py", "serve.py"],
        [
            "node",
            "node_modules/prettier/bin/prettier.cjs",
            "--check",
            "web/app.js",
            "web/index.html",
            "web/style.css",
            "web/legacy-theme.css",
        ],
        ["node", "--test"],
        ["node", "--check", "web/app.js"],
        [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", "test_*.py", "-v"],
        [sys.executable, "scripts/verify_reference.py"],
    ]
    if args.native:
        checks.append([sys.executable, "scripts/drill_native.py"])
    directory = ROOT / ".runtime/checks"
    directory.mkdir(parents=True, exist_ok=True)
    results = []
    for index, command in enumerate(checks):
        start = time.monotonic()
        env = os.environ.copy()
        env["PYTHONUTF8"] = "1"
        result = subprocess.run(command, cwd=ROOT, capture_output=True, timeout=180, env=env)
        log = result.stdout + b"\n" + result.stderr
        (directory / f"check-{index + 1}.log").write_bytes(log)
        results.append(
            {
                "command": [
                    "python" if x == sys.executable else "ruff" if x == ruff else x for x in command
                ],
                "returncode": result.returncode,
                "elapsed_seconds": time.monotonic() - start,
                "log_sha256": hashlib.sha256(log).hexdigest(),
            }
        )
        print(index + 1, result.returncode, command[1:4], flush=True)
        if result.returncode:
            print(log.decode("utf-8", errors="replace"), flush=True)
            break
    paths = [
        *ROOT.glob("thermal/*.py"),
        *ROOT.glob("scripts/*.py"),
        ROOT / "tests/test_energy.py",
        ROOT / "serve.py",
        *ROOT.glob("web/*.js"),
        *ROOT.glob("web/*.css"),
        ROOT / "web/index.html",
    ]
    evidence = {
        "passed": all(x["returncode"] == 0 for x in results) and len(results) == len(checks),
        "checks": results,
        "source_sha256_lf": {
            p.relative_to(ROOT).as_posix(): hashlib.sha256(
                p.read_bytes().replace(b"\r\n", b"\n")
            ).hexdigest()
            for p in sorted(paths)
        },
        "browser_scope": "No local browser automation; parent CUA review and hosted Chromium evidence are recorded separately.",
    }
    (ROOT / "evidence/local-checks.json").write_text(
        json.dumps(evidence, indent=2) + "\n", encoding="utf-8"
    )
    if not evidence["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
