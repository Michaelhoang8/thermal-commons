# Validation scope

The retained data contains four actually executed annual EnergyPlus 26.2.0 scenarios, 8,760 intervals and 42 series per scenario. Each native process completed with zero severe errors and two disclosed warnings. Full diagnostics and original native outputs are retained.

`evidence/independent-reconciliation.json` records the separately implemented stdlib verifier: 3,328,800 numeric comparisons, original-source and input-change checks, separate meter/output CSVs, SQLite integrity and values, end-use conservation, native annual-table rounding and conditioned floor area. It imports no application analysis helpers. It does not independently solve building physics.

The local suite currently has 24 Python tests, including the preserved original static-server test, and 11 unchanged JavaScript numerical tests. Temporary mutations test missing native hours, duplicate observations, altered CSV values/units, false completion, damaged compressed artifacts and malformed inventories. HTTP tests cover loopback Host/origin, malformed JSON, exact source downloads, transformed legacy HEAD and restricted static routes.

`evidence/native-recovery.json` records real native invalid-input failure, cancellation after the owned native PID appeared, successful subsequent annual execution/cache reuse, and abrupt owner-process death. The owner-loss case verifies both analytical-worker and native-child exit and absence of newly accepted results. The invalid empty model and cancellation circumstances are deliberate test fixtures.

The GitHub workflow runs offline retained-data verification and fresh native qualification on Ubuntu 24.04 and Windows 2022. Its browser job uses pinned Playwright 1.58.0 and retains video, screenshots and a trace. All three jobs passed in run 46336847062; [hosted evidence and retention limits](CI.md) distinguish the original CI oracle execution from local checks on the smaller uploaded artifact subset. Local browser evidence is captured separately by the parent CUA review session.

Final source/test hashes, executed command outcomes, peer-review scope and actual screenshots/download checks are recorded in the evidence inventory and review records when delivery is frozen.

## Actual browser review

The parent-operated local browser executed a new **0.82 lighting / 0.71 infiltration** scenario, reused that exact accepted input without another simulation, and cancelled a later **0.83 / 0.71** attempt. Read-only ledger reconciliation finds exactly one completed job, one cancelled job and one custom accepted folder, in addition to the four bundled reference scenarios. The cancelled native PID is absent; no analytical child remained at inspection.

The native UI downloads are retained as `evidence/browser-scenario.json`, `browser-hourly.csv` and `browser-native.zip`. The independent verifier checks 832,200 numeric values for this custom scenario, all 8,760 exported hourly rows and exact semantic equality of the downloaded JSON. The separate archive checker verifies all 12 ZIP members byte-for-byte against the accepted folder, including compressed/raw hashes and the matching completed job identity. These checks do not operate the browser or repeat the physics simulation.

Desktop and mobile review includes calendar keyboard selection, separate EPW endpoint versus modeled interval-mean weather, diagnostics, source records, cancellation, and all three preserved legacy solvers. Exact observations and image hashes are in [the browser record](../evidence/browser-session.json) and [capture manifest](screenshots/manifest.json). Native execution, UI operation, independent reconciliation and source-only peer review remain distinct evidence scopes.
