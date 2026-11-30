"""Install the exact official portable EnergyPlus release in owned local storage."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import tarfile
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
VERSION = "26.2.0"
ASSETS = {
    "Windows": (
        "EnergyPlus-26.2.0-4bd7a1f26f-Windows-x86_64.zip",
        "15ab698803f459444ec3e97ee52ab9f99db93a583819c7821b17dfcd7b4461e7",
        254821638,
    ),
    "Linux": (
        "EnergyPlus-26.2.0-4bd7a1f26f-Linux-Ubuntu24.04-x86_64.tar.gz",
        "b848da8236482a2171a67d7eab00c82162105b653ffab3ae3b6c2217c433a8a1",
        242428036,
    ),
}


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--system", choices=ASSETS, default=platform.system())
    args = parser.parse_args()
    filename, expected, size = ASSETS[args.system]
    target = ROOT / ".runtime/toolchain"
    target.mkdir(parents=True, exist_ok=True)
    archive = target / filename
    url = f"https://github.com/NatLabRockies/EnergyPlus/releases/download/v{VERSION}/{filename}"
    if not archive.exists() or digest(archive) != expected:
        temporary = archive.with_suffix(archive.suffix + ".partial")
        request = urllib.request.Request(url, headers={"User-Agent": "ThermalCommonsSource/1.0"})
        with (
            urllib.request.urlopen(request, timeout=60) as response,
            temporary.open("wb") as out,
        ):
            while chunk := response.read(1024 * 1024):
                out.write(chunk)
        if temporary.stat().st_size != size or digest(temporary) != expected:
            raise ValueError("Official release archive does not match pinned size/hash")
        os.replace(temporary, archive)
    destination = target / "energyplus"
    destination.mkdir(exist_ok=True)
    if args.system == "Windows":
        with zipfile.ZipFile(archive) as package:
            for member in package.infolist():
                resolved = (destination / member.filename).resolve()
                if not resolved.is_relative_to(destination.resolve()):
                    raise ValueError("Archive path escapes owned extraction directory")
            package.extractall(destination)
    else:
        with tarfile.open(archive) as package:
            package.extractall(destination, filter="data")
    name = "energyplus.exe" if args.system == "Windows" else "energyplus"
    executables = [p for p in destination.rglob(name) if p.is_file()]
    if len(executables) != 1:
        raise ValueError(f"Expected exactly one native executable, got {len(executables)}")
    receipt = {
        "version": VERSION,
        "url": url,
        "archive_sha256": expected,
        "archive_bytes": size,
        "executable": str(executables[0].resolve()),
        "executable_sha256": digest(executables[0]),
        "native_files": {
            p.name: digest(p)
            for p in sorted(executables[0].parent.iterdir())
            if p.is_file()
            and (
                p.suffix in (".exe", ".dll", ".idd", ".epJSON")
                or ".so" in p.name
                or p.name == "energyplus"
            )
        },
    }
    (target / "installed.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(receipt), flush=True)


if __name__ == "__main__":
    main()
