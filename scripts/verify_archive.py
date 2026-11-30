"""Verify an actual UI archive against immutable native artifacts and its job receipt."""

import argparse
import gzip
import hashlib
import json
from pathlib import Path
import zipfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--jobs", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    manifest = json.loads((args.directory / "manifest.json").read_text(encoding="utf-8"))
    with zipfile.ZipFile(args.archive) as package:
        names = package.namelist()
        assert len(names) == len(set(names))
        assert set(names) == {"manifest.json", *manifest["files"]}
        assert json.loads(package.read("manifest.json")) == manifest
        for name, entry in manifest["files"].items():
            raw = package.read(name)
            assert raw == (args.directory / name).read_bytes()
            assert len(raw) == entry["bytes"]
            assert hashlib.sha256(raw).hexdigest() == entry["sha256"]
            if "raw_sha256" in entry:
                expanded = gzip.decompress(raw)
                assert len(expanded) == entry["raw_bytes"]
                assert hashlib.sha256(expanded).hexdigest() == entry["raw_sha256"]
    completed = None
    if args.jobs:
        matches = []
        for path in args.jobs.glob("*.json"):
            job = json.loads(path.read_text(encoding="utf-8"))
            if job.get("run_id") == manifest["run_id"]:
                matches.append(job)
        assert len(matches) == 1 and matches[0]["state"] == "completed"
        assert matches[0]["identity"] == manifest["identity"]
        completed = matches[0]["id"]
    result = {
        "passed": True,
        "run_id": manifest["run_id"],
        "zip_sha256": hashlib.sha256(args.archive.read_bytes()).hexdigest(),
        "zip_bytes": args.archive.stat().st_size,
        "exact_members": len(names),
        "native_and_report_bytes_equal_accepted_folder": True,
        "completed_job_id": completed,
        "accepted_identity_matches_job": bool(args.jobs),
        "parameters": manifest["identity"]["parameters"],
        "verifier_sha256": hashlib.sha256(
            Path(__file__).read_bytes().replace(b"\r\n", b"\n")
        ).hexdigest(),
        "scope": "Read-only exact UI ZIP and immutable accepted-folder/job receipt reconciliation; no live API mutation.",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
