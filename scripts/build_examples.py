"""Execute four authored scenarios serially, retaining compact native evidence."""

import argparse
import json
from pathlib import Path
import shutil
import sys
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from thermal.contracts import SCENARIOS, canonical, sha
from thermal.engine import identity, load, run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", choices=SCENARIOS)
    args = parser.parse_args()
    summaries = []
    for name, parameters in SCENARIOS.items():
        if args.scenario and name != args.scenario:
            continue
        target = ROOT / "data/runs" / name
        wanted = sha(canonical(identity(parameters)))
        if target.exists():
            current, _ = load(target)
            if current["run_id"] == wanted:
                print(name, "retained identical accepted identity", flush=True)
                summaries.append(
                    {
                        "scenario": name,
                        "run_id": current["run_id"],
                        "measurements": current["measurements"],
                        "totals_kwh": current["totals_kwh"],
                        "warnings": current["diagnostics"]["warning_count"],
                        "reused": True,
                    }
                )
                continue
        staging = ROOT / ".runtime" / ("build-" + uuid.uuid4().hex)
        report = run(parameters, staging)
        compact = ROOT / ".runtime" / ("compact-" + uuid.uuid4().hex)
        compact.mkdir()
        for path in [*staging.glob("*.gz"), staging / "manifest.json"]:
            shutil.copyfile(path, compact / path.name)
        load(compact)
        if target.exists():
            target.rename(ROOT / ".runtime" / ("superseded-" + name + "-" + uuid.uuid4().hex))
        target.parent.mkdir(parents=True, exist_ok=True)
        compact.rename(target)
        entry = {
            "scenario": name,
            "run_id": report["run_id"],
            "measurements": report["measurements"],
            "totals_kwh": report["totals_kwh"],
            "warnings": report["diagnostics"]["warning_count"],
        }
        summaries.append(entry)
        print(json.dumps(entry), flush=True)
    (ROOT / "evidence/native-build.json").write_text(
        json.dumps(summaries, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
