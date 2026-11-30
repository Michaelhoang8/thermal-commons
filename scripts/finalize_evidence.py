"""Inventory exact deliverable bytes and verify local Markdown links/media."""

import hashlib
import json
from pathlib import Path
import re
import subprocess
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]


def main():
    captured = ROOT / "docs/screenshots/manifest.json"
    if captured.exists():
        media = json.loads(captured.read_text(encoding="utf-8"))
        entries = media.get("screenshots", media.get("images", []))
        if isinstance(entries, dict):
            entries = [dict(value, path=key) for key, value in entries.items()]
        for item in entries:
            path = ROOT / item["path"]
            if "sha256" in item:
                assert hashlib.sha256(path.read_bytes()).hexdigest() == item["sha256"]
    output = subprocess.check_output(
        ["git", "ls-files", "-c", "-o", "--exclude-standard"], cwd=ROOT, text=True, encoding="utf-8"
    )
    inventory = []
    for name in sorted(set(output.splitlines())):
        if name == "evidence/inventory.json":
            continue
        path = ROOT / name
        if not path.is_file():
            continue
        raw = path.read_bytes()
        if len(raw) > 50_000_000:
            raise ValueError(f"Oversized deliverable: {name}")
        inventory.append(
            {"path": name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        )
    broken = []
    for name in [
        "README.md",
        *[p.relative_to(ROOT).as_posix() for p in (ROOT / "docs").glob("*.md")],
    ]:
        path = ROOT / name
        text = path.read_text(encoding="utf-8")
        for target in re.findall(r"!?\[[^\]]*\]\(([^)]+)\)", text):
            if target.startswith(("http:", "https:", "#", "mailto:")):
                continue
            target = unquote(target.split("#")[0].strip("<>"))
            if not (path.parent / target).resolve().exists():
                broken.append({"document": name, "target": target})
    if broken:
        raise ValueError(f"Broken local links: {broken}")
    result = {
        "schema": 1,
        "scope": "Exact candidate working-tree bytes, excluding this self-referential inventory. Before publication these hashes are compared with the staged Git blobs. No ignored runtime or dependency files.",
        "files": inventory,
        "local_markdown_links": "passed",
    }
    (ROOT / "evidence/inventory.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "files": len(inventory),
                "bytes": sum(x["bytes"] for x in inventory),
                "local_links": "passed",
            }
        )
    )


if __name__ == "__main__":
    main()
