# Thermal Commons

Inspect whole-building EnergyPlus scenarios using an official DOE Small Office model and Government of Canada Calgary weather. A full-year hourly calendar links modeled energy, zone temperatures, original weather records and native diagnostics. New simulations have bounded execution, cancellation, immutable accepted results and reproducible native evidence.

The building is an adapted **U.S. reference model**, and the weather is a **composite typical year**. These are modeled design alternatives, not measured savings from a real Calgary property. Each scenario is independently autosized; capacities and assumptions are inspectable.

## Run

```sh
python serve.py --port 8920
```

Open `http://127.0.0.1:8920`. Python 3.13 is tested; viewing retained evidence needs no packages, cloud account, API key or installed simulator. Four genuine native annual runs are included.

- Select an accepted scenario and an hourly energy or zone-temperature field.
- Click the calendar, use its arrow keys, or move the day control. **Calendar difference** subtracts the compatible baseline only in the calendar; daily bars and detail values remain absolute scenario values.
- Open **Simulation & assumptions** for factors, source records, real floor geometry, equipment sizing and diagnostics.
- Download exact original inputs, full scenario JSON, hourly CSV or compressed original native outputs and their manifest.
- The preserved **Poisson field solver** is at `/legacy/`.

To execute a new scenario, install the exact official portable EnergyPlus 26.2.0 runtime:

```sh
python scripts/bootstrap_energyplus.py
python serve.py --port 8920
```

The bootstrap verifies the official archive's SHA-256, installs only under ignored `.runtime/`, and changes no system PATH. Windows x86-64 and Ubuntu 24.04 x86-64 are supported. The Windows download is about 255 MB. Retained annual runs took roughly 9–12 seconds and about 275 MiB peak working set on the local test machine; this is not a hardware-independent performance claim.

A repeated identical input reuses its accepted run. Cancelling or failing a new simulation preserves previous accepted runs. See the [runbook](docs/RUNBOOK.md).

## Executed results

| Authored scenario | Electricity, kWh/year | Natural gas, kWh/year |
| --- | ---: | ---: |
| Baseline | 63,842.9 | 29,250.9 |
| Lighting power −25% | 58,994.8 | 31,172.7 |
| Conditioned-zone infiltration −40% | 63,652.2 | 26,533.0 |
| Both changes | 58,635.9 | 28,496.4 |

Lighting electricity falls exactly 25% under the same schedule, but gas heating increases because internal heat gains fall. Reduced infiltration slightly increases cooling electricity. No tariff, carbon, payback or observed savings figure is inferred.

All retained runs have **two native warnings**, including an out-of-range intermediate psychrometric calculation. Full diagnostics remain visible and downloadable. Successful execution and accounting checks do not establish physical accuracy. The [model contract](docs/MODEL_CONTRACT.md) explains the controls, under-slab assumptions, independent autosizing, weather interpolation and fixed standard-time calendar.

## Verification

```sh
npm ci
npm test
python -m unittest discover -s tests -p "test_*.py" -v
python scripts/verify_reference.py
python scripts/drill_native.py
```

The last command requires the simulator. The independent verifier imports no application analysis helpers: it checks original sources, authored input changes, **8,760 hours × 42 series × 4 scenarios**, the separate meter CSV, native SQLite, end-use conservation, annual summary rounding and the direct lighting relationship. It performs **3,328,800 numeric comparisons**. This is accounting/provenance verification, not an independent physics simulation.

Python tests cover strict contracts, corrupted/truncated outputs, meter units, immutable artifacts, deadlines, cancellation and actual HTTP/legacy boundaries. The original 11 numerical JavaScript tests remain intact. Real native recovery evidence covers invalid-model failure, active-process cancellation, successful subsequent execution, idempotent reuse and abrupt owner death. [Validation](docs/VALIDATION.md) distinguishes executed checks, peer-review scope and hosted browser evidence.

CI runs offline retained-data checks plus a fresh native run and recovery drill on Windows and Ubuntu. Its separate pinned Chromium workflow exercises real native execution, cache reuse, cancellation, independently verified downloads, mobile layout and the legacy worker. All three jobs passed in [run 46336847062](https://github.com/Michaelhoang8/thermal-commons/actions/runs/46336847062). [Hosted evidence](docs/CI.md) retains the original reports, screenshots, video and trace, including explicit limits on raw native files not uploaded by CI.

## Job and sources

The rebuild maps to the primary Egis Group [Energy Specialist – Buildings](https://jobs.smartrecruiters.com/EgisGroup/744000160910555) description: energy modeling, analytical work and technical reporting. That Toronto posting is **expired**, and its 5+ years and professional qualifications make it an experienced stretch reference. Its original publication date was not established. The project does not demonstrate field audits, CEM/PEng status or measured M&V work. See [role mapping](docs/job-source.json) and the [interview guide](docs/INTERVIEW.md).

The weather is **NRCan CWEC 2023, Calgary International A, station 3031092**, preserving 8,760 records, flags and selected month years. It joins representative months from nine years, not one continuous observed year. Contains information licensed under the Open Government Licence – Canada. The EnergyPlus input licence and local Gabarito/Recursive font OFLs remain separate from the application's MIT licence.

[Provenance](docs/PROVENANCE.md) · [Source manifest](sources/manifest.json) · [Architecture](docs/ARCHITECTURE.md) · [Original solver documentation](docs/LEGACY.md)

## Running-workflow screenshots

[Watch the actual hosted workflow recording](evidence/ci/46336847062/browser-workflow.mp4) · [Hosted calendar PNG](evidence/ci/46336847062/actual-browser-workflow/calendar.png) · [Hosted mobile PNG](evidence/ci/46336847062/actual-browser-workflow/mobile.png)

The following later mobile capture verifies the responsive day-profile correction: 12 px labels and a 335 × 190 chart, with five bounded hour ticks. Earlier captures and the original hosted recording remain unchanged and predate this visual correction. [Follow-up evidence](evidence/mobile-dayprofile-browser.json) · [Exact capture identity](docs/screenshots/mobile-dayprofile-manifest.json).

![Responsive mobile day profile with readable labels](docs/screenshots/mobile-dayprofile.jpg)

These are actual local browser captures. The custom scenario uses lighting factor **0.82** and infiltration factor **0.71**. Its downloaded JSON, all 8,760 CSV rows and every native archive member independently match the immutable accepted result. The later **0.83 / 0.71** attempt was cancelled without replacing that result.

![Hourly energy calendar](docs/screenshots/calendar.jpg)

<details>
<summary>Calendar comparison, source inspection and simulation workflow</summary>

![Calendar difference from the compatible baseline](docs/screenshots/delta.jpg)

![Selected winter hour with absolute scenario and source weather values](docs/screenshots/selected-hour.jpg)

![Building geometry, assumptions and equipment sizing](docs/screenshots/building.jpg)

![Original reference-building and typical-year weather sources](docs/screenshots/source.jpg)

![Retained native warnings and diagnostics](docs/screenshots/diagnostics.jpg)

![Accepted custom EnergyPlus scenario](docs/screenshots/scenario.jpg)

![Cancelled attempt with the previous accepted result retained](docs/screenshots/cancellation.jpg)

![Mobile hourly calendar](docs/screenshots/mobile.jpg)

![Preserved Poisson solver and convergence comparison](docs/screenshots/legacy.jpg)

</details>

[Capture manifest](docs/screenshots/manifest.json) · [Browser workflow record](evidence/browser-session.json) · [JSON/CSV reconciliation](evidence/browser-download-verification.json) · [Native archive reconciliation](evidence/browser-native-verification.json) · [Cancellation reconciliation](evidence/browser-cancellation-verification.json)
