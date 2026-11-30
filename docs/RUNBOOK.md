# Local operation

Python 3.13 is tested. The service and independent oracle use the standard library. Node 24.20 runs the original tests and Prettier 3.7.4; Ruff 0.14.6 checks authored Python. Hosted browser checks use Playwright 1.58.0 on Ubuntu 24.04.

Start `python serve.py --port 8920 --state .runtime/review`. The service binds `127.0.0.1`; use that exact host/port. State contains accepted immutable folders, staging work and job receipts. Ctrl+C closes the owned worker pipe and reaps its native child.

## Reproduce

```sh
python scripts/acquire_sources.py
python scripts/bootstrap_energyplus.py
python scripts/convert_sources.py
python scripts/build_examples.py
python scripts/verify_reference.py
```

Acquisition checks existing pinned metadata instead of silently accepting changed publisher downloads. Native conversion keeps original source bytes and writes derived JSON separately. Four annual scenarios run serially. Superseded compact examples are retained under uniquely named ignored `.runtime/superseded-*` folders; accepted runtime studies are not rewritten.

Standalone execution uses a new directory:

```sh
python -m thermal.cli --parameters '{"lighting":0.82,"infiltration":0.71}' --output .runtime/my-scenario
python scripts/verify_reference.py .runtime/my-scenario --output .runtime/my-reference-check.json
```

The CLI refuses an existing output directory. It does not publish into a service's accepted state. Native inputs, source/runtime/implementation identities and original outputs remain available.

## Verify downloaded evidence

```sh
python scripts/verify_reference.py .runtime/review/accepted/RUN_ID --report evidence/browser-scenario.json --csv evidence/browser-hourly.csv --output evidence/browser-download-verification.json
python scripts/verify_archive.py .runtime/review/accepted/RUN_ID evidence/browser-native.zip --jobs .runtime/review/jobs --output evidence/browser-native-verification.json
```

Use the run ID in the downloaded JSON. A bundled scenario is instead under `data/runs/baseline`, `lighting`, `envelope` or `combined`. The verifier compares every JSON value and exported CSV row with exact native evidence without application report helpers.

## Failure and cleanup

`python scripts/drill_native.py` uses temporary owned directories and real processes: an explicitly invalid empty model, cancellation of an active simulation, successful recovery, exact cache reuse and abrupt service-equivalent parent death. It never kills by process name or touches other projects.

Failed stages remain available. Startup marks abandoned queued/running job receipts as interrupted, and loads only complete hash-verified accepted folders. Damaged accepted folders remain on disk but are omitted with a visible issue. Do not edit accepted folders; use a new state directory for a clean experiment.

Native warnings are visible. Original `.err`, `.end`, `.eio`, `.sql`, CSV, model and weather bytes are retained as gzip files. Downloaded ZIPs include those files and the hash manifest; decompress SQLite before opening it in a database viewer.

Runtime binaries are rehydratable and ignored. Local source and runtime installation are trusted workstation inputs, not a hostile-code sandbox. The service supplies no remote authentication or production multi-user guarantee.
