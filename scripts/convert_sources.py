"""Use the pinned native parser to convert source IDF/DDY without editing originals."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from thermal.contracts import canonical, sha, source_snapshot


def main():
    tool = json.loads((ROOT / ".runtime/toolchain/installed.json").read_text(encoding="utf-8"))
    exe = Path(tool["executable"])
    if sha(exe.read_bytes()) != tool["executable_sha256"]:
        raise ValueError("Native executable changed")
    manifest, blobs = source_snapshot()
    output = ROOT / "sources/converted"
    output.mkdir(exist_ok=True)
    files = {}
    with tempfile.TemporaryDirectory(prefix="convert-", dir=ROOT / ".runtime") as temp:
        work = Path(temp)
        inputs = {
            "reference": blobs["model/SmallOffice.idf"],
            "design": blobs["weather/Calgary.ddy"]
            + b"\nBuilding,Weather conversion;\nGlobalGeometryRules,UpperLeftCorner,CounterClockWise,Relative;\nVersion,26.2;\n",
        }
        for name, raw in inputs.items():
            source = work / (name + ".idf")
            source.write_bytes(raw)
            subprocess.run(
                [str(exe), "--convert-only", "-d", str(work), str(source)],
                check=True,
                timeout=30,
                capture_output=True,
            )
            parsed = json.loads((work / (name + ".epJSON")).read_text(encoding="utf-8"))
            data = canonical(parsed) + b"\n"
            path = output / (name + ".epJSON")
            path.write_bytes(data)
            files[path.name] = {"sha256": sha(data), "bytes": len(data)}
    receipt = {
        "schema": 1,
        "native_version": tool["version"],
        "native_archive_sha256": tool["archive_sha256"],
        "native_executable_sha256": tool["executable_sha256"],
        "source_files": {
            k: v["sha256"]
            for k, v in manifest["files"].items()
            if k in ("model/SmallOffice.idf", "weather/Calgary.ddy")
        },
        "design_wrapper": "Added minimal Building, GlobalGeometryRules and Version solely to satisfy the native converter's required objects. Only Site:Location and selected SizingPeriod:DesignDay objects enter modeled scenarios.",
        "files": files,
    }
    (output / "manifest.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
