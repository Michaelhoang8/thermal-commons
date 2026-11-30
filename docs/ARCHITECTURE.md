# Execution and evidence

The Python HTTP service serves a buildless local interface and one analytical worker at a time. EnergyPlus is the actual native simulator; the application does not substitute a hand-written heating formula for it. The old Poisson solver remains independent at `/legacy/`.

An OS lifetime lock owns each state directory before startup recovery. A second service fails closed without touching live job receipts. Windows uses a nonblocking byte-range lock and Linux uses `flock`; ownership is released only after the analytical worker stops, or automatically when the owner process dies.

`thermal/model.py` applies the declared transformations to native-converted reference JSON. `thermal/engine.py` writes private immutable model/weather snapshots, launches the pinned native executable with one requested thread, monitors its owned PID, and checks outputs. `thermal/report.py` reads native SQLite and CSV. `scripts/verify_reference.py` separately reimplements input, provenance, CSV/SQL and energy-accounting checks without importing the application package.

## Admission and publication

The run identity binds scenario parameters, numerical implementation hashes, every source-file hash, the conversion receipt, runtime executable/library/IDD/schema inventory, and the actual generated input bytes. The worker rechecks the identity after execution. A changed source, native runtime or numerical implementation cannot be silently attached to an earlier calculation.

The analytical source inventory is frozen at module import. A long-lived process rejects later source changes instead of labeling old imported functions with new disk hashes. Service publication repeats the admission identity check.

Outputs are written to a unique staging directory. Only a completed, reconciled, hash-verified run is renamed into the accepted directory. Cancellation and this rename share one service lock. A cancellation accepted before publication retains previous runs. A cancellation requested after publication is rejected as no longer active. If a later job-receipt write fails after the accepted rename, the service reports the accepted result rather than claiming it was cancelled.

On restart, an unfinished job receipt is first reconciled against a fully verified accepted run with the same exact identity. A rename that succeeded before process death becomes a completed job; unmatched abandoned work becomes interrupted. A temporary filesystem fixture covers that boundary without claiming an actual power-loss test.

A repeated identical input reuses its accepted identity. Published run folders are immutable. Historical retained artifacts can be viewed without a runtime installation; new native execution requires the pinned runtime. Source/runtime differences make a new identity rather than overwriting an old one. The UI only enables numerical subtraction when the implementation, source, conversion and runtime identities agree.

## Ownership and bounds

The service launches its Python analytical worker with a private stdin pipe. The worker watches that pipe using unbuffered descriptor reads. An explicit cancellation or abrupt service-owner death closes the pipe; the worker cancels and reaps its exact native child. Standalone CLI execution does not install this owner guard.

Native execution has a 90-second deadline and a polled 600 MiB working-set budget. These are application monitoring limits, not an OS sandbox or a hard cgroup. The service has a 110-second worker deadline, then closes the owner pipe and waits for cleanup. No auxiliary EnergyPlus tool is launched during a run. One process performs native CSV and SQLite output directly.

The HTTP service binds loopback, requires the exact Host/port, rejects cross-origin mutations, accepts at most eight concurrent request threads and 4 KiB JSON request bodies with an absolute five-second read deadline. It exposes fixed source routes and generated artifacts, not arbitrary filesystem paths. At most 24 accepted local runs and 100 job receipts are admitted per state directory.

The boundary is a trusted local workstation. The app does not provide remote authentication, multi-user authorization, hostile filesystem isolation or signed forensic evidence. Hashes detect drift relative to retained manifests; a local administrator able to rewrite both code and manifests is outside that boundary.

## UI state

The accepted scenario and draft parameters are separate. Submitting or cancelling work does not clear the displayed accepted result. Scenario fetches use a selection epoch so an older asynchronous response cannot overwrite a newer selection. The hour index is shared by the calendar, day profile, native zone readout and original-weather trace. The building outline uses actual reference floor vertices.
