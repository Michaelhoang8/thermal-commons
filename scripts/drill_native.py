"""Exercise real native failure/cancellation, cache, recovery and owner-pipe loss."""

import argparse
import ctypes
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from thermal.contracts import implementation
from thermal.engine import execute, load, toolchain
from thermal.service import Service


def alive(pid):
    if os.name == "nt":
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.OpenProcess.restype = ctypes.c_void_p
        kernel.CloseHandle.argtypes = [ctypes.c_void_p]
        kernel.GetExitCodeProcess.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_ulong)]
        handle = kernel.OpenProcess(0x1000, False, pid)
        if not handle:
            return False
        try:
            status = ctypes.c_ulong()
            return (
                bool(kernel.GetExitCodeProcess(handle, ctypes.byref(status)))
                and status.value == 259
            )
        finally:
            kernel.CloseHandle(handle)
    path = Path(f"/proc/{pid}/stat")
    try:
        return path.read_text().split(")", 1)[1].strip().split()[0] != "Z"
    except FileNotFoundError:
        return False


def until(predicate, seconds=35):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        value = predicate()
        if value:
            return value
        time.sleep(0.05)
    raise AssertionError("Expected native lifecycle transition did not occur")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "evidence/native-recovery.json")
    args = parser.parse_args()
    checks = []
    exe, tool = toolchain()
    with tempfile.TemporaryDirectory(prefix="native-drill-", dir=ROOT / ".runtime") as temporary:
        directory = Path(temporary)
        failed = directory / "invalid"
        failed.mkdir()
        (failed / "invalid.epJSON").write_text("{}", encoding="utf-8")
        try:
            execute([str(exe), "-d", ".", "invalid.epJSON"], failed, threading.Event())
        except RuntimeError:
            assert "Fatal" in (failed / "eplusout.err").read_text(encoding="utf-8") or "Fatal" in (
                failed / "stdout.log"
            ).read_text(encoding="utf-8")
            checks.append(
                {
                    "check": "actual native invalid-model failure",
                    "passed": True,
                    "fixture": "Authored empty epJSON, not publisher source",
                }
            )
        else:
            raise AssertionError("Invalid native input unexpectedly succeeded")
        service = Service(directory / "service")
        try:
            before = len(service.entries)
            job = service.submit({"lighting": 0.83, "infiltration": 0.72})
            process_path = service.staging / job["id"] / "process.json"
            until(process_path.exists)
            pid = json.loads(process_path.read_text())["pid"]
            assert alive(pid)
            service.cancel(job["id"])
            until(lambda: service.get_job(job["id"])["state"] == "cancelled")
            until(lambda: not alive(pid), 10)
            assert len(service.entries) == before
            checks.append(
                {
                    "check": "cancel actual native process before acceptance",
                    "passed": True,
                    "native_pid": pid,
                    "accepted_runs_unchanged": before,
                }
            )
            until(lambda: service.active is None)
            recovered = service.submit({"lighting": 0.83, "infiltration": 0.72})
            until(lambda: service.get_job(recovered["id"])["state"] in ("completed", "failed"), 60)
            receipt = service.get_job(recovered["id"])
            assert receipt["state"] == "completed", receipt
            assert len(service.entries) == before + 1
            load(service.artifact_path(receipt["run_id"]))
            until(lambda: service.active is None)
            retry = service.submit({"lighting": 0.83, "infiltration": 0.72})
            assert retry == {"state": "cached", "run_id": receipt["run_id"]}
            checks.append(
                {
                    "check": "new actual run after cancellation and exact idempotent reuse",
                    "passed": True,
                    "run_id": receipt["run_id"],
                    "accepted_runs": before + 1,
                }
            )
        finally:
            service.close()
        owner_state = directory / "owner-state"
        ownership = directory / "ownership.json"
        code = """import json,sys,time
from pathlib import Path
from thermal.service import Service
s=Service(Path(sys.argv[1]));j=s.submit({'lighting':.87,'infiltration':.74})
while s.worker is None:time.sleep(.01)
Path(sys.argv[2]).write_text(json.dumps({'worker_pid':s.worker.pid,'job':j['id']}))
time.sleep(120)
"""
        with (directory / "owner.log").open("wb") as log:
            owner = subprocess.Popen(
                [sys.executable, "-c", code, str(owner_state), str(ownership)],
                cwd=ROOT,
                stdout=log,
                stderr=subprocess.STDOUT,
            )
        try:
            until(ownership.exists)
            own = json.loads(ownership.read_text())
            process_path = owner_state / "staging" / own["job"] / "process.json"
            until(process_path.exists)
            native = json.loads(process_path.read_text())["pid"]
            assert alive(native)
            owner.kill()
            owner.wait(timeout=5)
            until(lambda: not alive(native) and not alive(own["worker_pid"]), 15)
            assert not list((owner_state / "accepted").iterdir())
            checks.append(
                {
                    "check": "abrupt HTTP-service-equivalent owner death closes private pipe and reaps native child",
                    "passed": True,
                    "owner_pid": owner.pid,
                    "worker_pid": own["worker_pid"],
                    "native_pid": native,
                    "accepted_new_runs": 0,
                }
            )
        finally:
            if owner.poll() is None:
                owner.kill()
                owner.wait(timeout=5)
    outcome = {
        "passed": True,
        "scope": "Actual local native EnergyPlus and real owned-process lifecycle; authored invalid-input and cancellation fixtures",
        "implementation": implementation(),
        "tool": tool,
        "checks": checks,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(outcome, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"passed": True, "checks": len(checks)}))


if __name__ == "__main__":
    main()
