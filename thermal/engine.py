"""Single owned native process, immutable inputs, bounded execution and acceptance."""

import ctypes
import gzip
import hashlib
import os
from pathlib import Path
import subprocess
import threading
import time

from .contracts import (
    ROOT,
    canonical,
    decode,
    implementation,
    scenario,
    sha,
    source_snapshot,
)
from .model import build, geometry
from .report import extract

RETAINED = (
    "eplusout.sql",
    "eplusout.csv",
    "eplusmtr.csv",
    "eplusout.err",
    "eplusout.end",
    "eplustbl.csv",
    "eplusout.eio",
    "stdout.log",
    "input.epJSON",
    "weather.epw",
)
MAX_SECONDS = 90
MAX_MEMORY = 600 * 1024 * 1024


class Cancelled(Exception):
    pass


def file_hash(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def toolchain():
    receipt = decode((ROOT / ".runtime/toolchain/installed.json").read_bytes())
    path = Path(receipt["executable"])
    if receipt["version"] != "26.2.0" or not receipt.get("native_files"):
        raise ValueError("Run scripts/bootstrap_energyplus.py for the pinned runtime")
    for name, expected in receipt["native_files"].items():
        candidate = path.parent / name
        if candidate.parent != path.parent or file_hash(candidate) != expected:
            raise ValueError("Native runtime integrity failure")
    return path, {k: v for k, v in receipt.items() if k != "executable"}


def identity(parameters):
    parameters = scenario(parameters)
    _, tool = toolchain()
    sources, _ = source_snapshot()
    model = build(parameters)
    return {
        "schema": 1,
        "parameters": parameters,
        "implementation": implementation(),
        "source_files": {k: v["sha256"] for k, v in sources["files"].items()},
        "conversion_sha256": sha((ROOT / "sources/converted/manifest.json").read_bytes()),
        "tool": tool,
        "input_sha256": sha(canonical(model) + b"\n"),
    }


def memory_bytes(process):
    if os.name == "nt":

        class Info(ctypes.Structure):
            _fields_ = [("cb", ctypes.c_ulong), ("faults", ctypes.c_ulong)] + [
                (name, ctypes.c_size_t)
                for name in (
                    "peak",
                    "current",
                    "qpp",
                    "qp",
                    "qnp",
                    "qn",
                    "page",
                    "peakpage",
                )
            ]

        info = Info()
        info.cb = ctypes.sizeof(info)
        if ctypes.windll.psapi.GetProcessMemoryInfo(
            ctypes.c_void_p(int(process._handle)),
            ctypes.byref(info),
            ctypes.sizeof(info),
        ):
            return info.peak
    else:
        try:
            for line in Path(f"/proc/{process.pid}/status").read_text().splitlines():
                if line.startswith("VmHWM:"):
                    return int(line.split()[1]) * 1024
        except (FileNotFoundError, ProcessLookupError):
            pass
    return 0


def execute(command, directory, cancel, timeout=MAX_SECONDS, env=None):
    start = time.monotonic()
    peak = 0
    process = None
    with (Path(directory) / "stdout.log").open("wb") as log:
        try:
            if cancel.is_set():
                raise Cancelled("Simulation cancelled before launch")
            process = subprocess.Popen(
                command,
                cwd=directory,
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=subprocess.STDOUT,
                env=env,
            )
            (Path(directory) / "process.json").write_bytes(
                canonical({"pid": process.pid, "command": command}) + b"\n"
            )
            while process.poll() is None:
                peak = max(peak, memory_bytes(process))
                if cancel.is_set():
                    raise Cancelled("Simulation cancelled; accepted runs retained")
                if time.monotonic() - start > timeout:
                    raise RuntimeError("Native simulation exceeded the execution deadline")
                if peak > MAX_MEMORY:
                    raise RuntimeError("Native simulation exceeded the memory budget")
                time.sleep(0.05)
            if cancel.is_set():
                raise Cancelled("Simulation cancelled before acceptance")
            if process.returncode:
                raise RuntimeError(
                    f"Native simulation failed with exit code {process.returncode}; diagnostics retained"
                )
        finally:
            if process is not None and process.poll() is None:
                process.kill()
                process.wait(timeout=10)
    return {
        "elapsed_seconds": time.monotonic() - start,
        "peak_working_set_bytes": peak,
        "native_returncode": process.returncode,
    }


def run(parameters, directory, cancel=None):
    cancel = cancel or threading.Event()
    directory = Path(directory).resolve()
    directory.mkdir(parents=True, exist_ok=False)
    parameters = scenario(parameters)
    admitted = identity(parameters)
    exe, _ = toolchain()
    model = build(parameters)
    _, blobs = source_snapshot()
    model_bytes = canonical(model) + b"\n"
    if sha(model_bytes) != admitted["input_sha256"]:
        raise ValueError("Model changed during admission")
    (directory / "input.epJSON").write_bytes(model_bytes)
    (directory / "weather.epw").write_bytes(blobs["weather/Calgary.epw"])
    if sha(blobs["weather/Calgary.epw"]) != admitted["source_files"]["weather/Calgary.epw"]:
        raise ValueError("Weather changed during admission")
    env = os.environ.copy()
    env.update(OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")
    measurements = execute(
        [str(exe), "-j", "1", "-w", "weather.epw", "-d", ".", "input.epJSON"],
        directory,
        cancel,
        env=env,
    )
    report = extract(directory)
    if identity(parameters) != admitted:
        raise ValueError("Source, runtime or implementation changed during execution")
    if cancel.is_set():
        raise Cancelled("Simulation cancelled before acceptance")
    run_id = sha(canonical(admitted))
    report.update(
        run_id=run_id,
        parameters=parameters,
        identity=admitted,
        measurements=measurements,
        floors=geometry(model),
    )
    files = {}
    report_raw = canonical(report) + b"\n"
    (directory / "report.json.gz").write_bytes(gzip.compress(report_raw, mtime=0))
    files["report.json.gz"] = {
        "sha256": file_hash(directory / "report.json.gz"),
        "bytes": (directory / "report.json.gz").stat().st_size,
    }
    for name in RETAINED:
        raw = (directory / name).read_bytes()
        target = directory / (name + ".gz")
        target.write_bytes(gzip.compress(raw, mtime=0))
        files[target.name] = {
            "sha256": file_hash(target),
            "bytes": target.stat().st_size,
            "raw_sha256": sha(raw),
            "raw_bytes": len(raw),
        }
    manifest = {
        "schema": 1,
        "run_id": run_id,
        "identity": admitted,
        "files": files,
        "measurements": measurements,
    }
    (directory / "manifest.json").write_bytes(canonical(manifest) + b"\n")
    return report


def load(directory):
    directory = Path(directory)
    manifest = decode((directory / "manifest.json").read_bytes())
    expected = {"report.json.gz", *(name + ".gz" for name in RETAINED)}
    if (
        not isinstance(manifest, dict)
        or manifest.get("schema") != 1
        or not isinstance(manifest.get("files"), dict)
        or set(manifest["files"]) != expected
    ):
        raise ValueError("Malformed accepted manifest")
    if sha(canonical(manifest["identity"])) != manifest["run_id"]:
        raise ValueError("Accepted identity hash mismatch")
    report_compressed = None
    for name, item in manifest["files"].items():
        if (
            not isinstance(item, dict)
            or type(item.get("bytes")) is not int
            or not isinstance(item.get("sha256"), str)
        ):
            raise ValueError("Malformed artifact entry")
        path = directory / name
        raw = path.read_bytes()
        if len(raw) != item["bytes"] or sha(raw) != item["sha256"]:
            raise ValueError("Accepted artifact integrity failure")
        if name == "report.json.gz":
            report_compressed = raw
    import io

    with gzip.GzipFile(fileobj=io.BytesIO(report_compressed), mode="rb") as stream:
        raw = stream.read(12_000_001)
    if len(raw) > 12_000_000:
        raise ValueError("Accepted report exceeds bound")
    report = decode(raw)
    if report.get("run_id") != manifest["run_id"] or report.get("identity") != manifest["identity"]:
        raise ValueError("Accepted report identity mismatch")
    return report, manifest
