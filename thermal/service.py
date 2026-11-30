"""Immutable accepted runs and one owned analytical worker at a time."""

import os
from pathlib import Path
import subprocess
import sys
import threading
import time
import uuid

from .contracts import ROOT, canonical, decode, scenario, sha
from .engine import identity, load


def atomic_json(path, value):
    temporary = path.with_name(path.name + ".tmp-" + uuid.uuid4().hex)
    with temporary.open("wb") as stream:
        stream.write(canonical(value) + b"\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)


def summary(report):
    return {key: report[key] for key in ("run_id", "parameters", "totals_kwh", "measurements")} | {
        "warning_count": report["diagnostics"]["warning_count"],
        "hours": report["hours"],
    }


class Service:
    def __init__(self, state):
        self.state = Path(state).resolve()
        self.state.mkdir(parents=True, exist_ok=True)
        self._state_lock = (self.state / "owner.lock").open("a+b")
        try:
            if self._state_lock.seek(0, os.SEEK_END) == 0:
                self._state_lock.write(b"0")
                self._state_lock.flush()
            self._state_lock.seek(0)
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(self._state_lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(self._state_lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            self._state_lock.close()
            raise RuntimeError("This state directory already has a live service owner") from error
        try:
            self._initialize()
        except Exception:
            self._release_state_lock()
            raise

    def _release_state_lock(self):
        if self._state_lock.closed:
            return
        self._state_lock.seek(0)
        if os.name == "nt":
            import msvcrt

            msvcrt.locking(self._state_lock.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl

            fcntl.flock(self._state_lock.fileno(), fcntl.LOCK_UN)
        self._state_lock.close()

    def _initialize(self):
        self.accepted = self.state / "accepted"
        self.jobs_path = self.state / "jobs"
        self.staging = self.state / "staging"
        for path in (self.accepted, self.jobs_path, self.staging):
            path.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.worker = None
        self.thread = None
        self.active = None
        self.cancelled = False
        self.closing = False
        self.entries = {}
        self.issues = []
        for parent in (ROOT / "data/runs", self.accepted):
            if not parent.exists():
                continue
            for path in sorted(parent.iterdir()):
                if not path.is_dir():
                    continue
                try:
                    report, _ = load(path)
                    self.entries[report["run_id"]] = {
                        "path": path,
                        "summary": summary(report),
                    }
                except (ValueError, OSError, KeyError, TypeError) as error:
                    self.issues.append(f"Retained but unavailable artifact {path.name}: {error}")
        self.jobs = {}
        for path in self.jobs_path.glob("*.json"):
            try:
                job = decode(path.read_bytes())
                if job["state"] in ("queued", "running"):
                    entry = self.entries.get(job.get("run_id"))
                    accepted = load(entry["path"])[0] if entry else None
                    if accepted and accepted["identity"] == job.get("identity"):
                        job.update(
                            state="completed",
                            recovery="Accepted rename completed before the previous owner wrote its final job receipt",
                        )
                        job.pop("error", None)
                    else:
                        job.update(
                            state="interrupted",
                            error="Previous service owner ended; accepted runs retained",
                        )
                    atomic_json(path, job)
                self.jobs[job["id"]] = job
            except (ValueError, OSError, KeyError, TypeError):
                self.issues.append(f"Unreadable job receipt {path.name}")

    def list(self):
        with self.lock:
            return [entry["summary"] for entry in self.entries.values()]

    def current_job(self):
        with self.lock:
            return dict(self.jobs[self.active]) if self.active is not None else None

    def report(self, run_id):
        with self.lock:
            entry = self.entries.get(run_id)
        if entry is None:
            raise KeyError("Unknown accepted run")
        report = load(entry["path"])[0]
        if report["run_id"] != run_id:
            raise ValueError("Accepted artifact was replaced on disk; restart to rescan studies")
        return report

    def artifact_path(self, run_id):
        with self.lock:
            if run_id not in self.entries:
                raise KeyError("Unknown accepted run")
            return self.entries[run_id]["path"]

    def submit(self, parameters):
        parameters = scenario(parameters)
        admitted = identity(parameters)
        run_id = sha(canonical(admitted))
        with self.lock:
            if self.closing:
                raise RuntimeError("Service is shutting down")
            if self.active is not None:
                raise RuntimeError("A simulation is already running")
            if run_id in self.entries:
                load(self.entries[run_id]["path"])
                return {"state": "cached", "run_id": run_id}
            if len(self.jobs) >= 100 or len(self.entries) >= 24:
                raise RuntimeError(
                    "Local study storage limit reached; use a separate state directory"
                )
            job_id = uuid.uuid4().hex
            job = {
                "id": job_id,
                "run_id": run_id,
                "parameters": parameters,
                "state": "queued",
                "created_at": time.time(),
                "identity": admitted,
            }
            self.jobs[job_id] = job
            self.active = job_id
            self.cancelled = False
            atomic_json(self.jobs_path / (job_id + ".json"), job)
            self.thread = threading.Thread(target=self._work, args=(job_id,), daemon=True)
            self.thread.start()
            return dict(job)

    def get_job(self, job_id):
        with self.lock:
            if job_id not in self.jobs:
                raise KeyError("Unknown simulation job")
            return dict(self.jobs[job_id])

    def cancel(self, job_id):
        with self.lock:
            if self.active != job_id:
                raise RuntimeError("Only an active simulation can be cancelled")
            self.cancelled = True
            if self.worker and self.worker.stdin and not self.worker.stdin.closed:
                self.worker.stdin.close()
            return {"state": "cancelling", "id": job_id}

    def _work(self, job_id):
        directory = self.staging / job_id
        log_path = self.staging / (job_id + ".log")
        try:
            with self.lock:
                job = self.jobs[job_id]
                if self.cancelled:
                    raise InterruptedError("Simulation cancelled before launch")
                job["state"] = "running"
                atomic_json(self.jobs_path / (job_id + ".json"), job)
                with log_path.open("wb") as log:
                    self.worker = subprocess.Popen(
                        [
                            sys.executable,
                            "-m",
                            "thermal.cli",
                            "--parameters",
                            canonical(job["parameters"]).decode(),
                            "--output",
                            str(directory),
                            "--owned-parent",
                        ],
                        cwd=ROOT,
                        stdin=subprocess.PIPE,
                        stdout=log,
                        stderr=subprocess.STDOUT,
                    )
            try:
                code = self.worker.wait(timeout=110)
            except subprocess.TimeoutExpired:
                with self.lock:
                    if self.worker.stdin and not self.worker.stdin.closed:
                        self.worker.stdin.close()
                try:
                    self.worker.wait(timeout=12)
                except subprocess.TimeoutExpired:
                    self.worker.kill()
                    self.worker.wait(timeout=5)
                raise RuntimeError("Analytical worker deadline exceeded") from None
            with self.lock:
                if self.cancelled or code == 2:
                    raise InterruptedError("Simulation cancelled; accepted runs retained")
                if code:
                    raise RuntimeError(
                        "Simulation failed; native diagnostics retained in the job directory"
                    )
                report, manifest = load(directory)
                if manifest["identity"] != job["identity"] or report["run_id"] != job["run_id"]:
                    raise ValueError("Admission and completed simulation identities differ")
                if identity(job["parameters"]) != job["identity"]:
                    raise ValueError("Source/runtime identity changed before publication")
                target = self.accepted / report["run_id"]
                # Cancellation and publication are serialized by this same lock.
                os.replace(directory, target)
                self.entries[report["run_id"]] = {
                    "path": target,
                    "summary": summary(report),
                }
                job.update(state="completed", finished_at=time.time())
                atomic_json(self.jobs_path / (job_id + ".json"), job)
        except Exception as error:
            with self.lock:
                job = self.jobs[job_id]
                # A failure after publication must not pretend the accepted result was lost.
                published = job["run_id"] in self.entries
                job.update(
                    state="completed"
                    if published
                    else "cancelled"
                    if isinstance(error, InterruptedError)
                    else "failed",
                    error=str(error),
                    finished_at=time.time(),
                )
                atomic_json(self.jobs_path / (job_id + ".json"), job)
        finally:
            with self.lock:
                if self.worker and self.worker.stdin and not self.worker.stdin.closed:
                    self.worker.stdin.close()
                self.worker = None
                self.active = None

    def close(self):
        with self.lock:
            self.closing = True
            if self.active:
                self.cancel(self.active)
        if self.thread:
            self.thread.join(timeout=15)
            if self.thread.is_alive():
                raise RuntimeError("Owned worker is still stopping; state ownership retained")
        self._release_state_lock()
