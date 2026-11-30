# Hosted execution evidence

## Responsive chart follow-up

[Run 46338852358](https://github.com/Michaelhoang8/thermal-commons/actions/runs/46338852358) passed all three jobs for `f11dc4c3658f3d02db4348447c7e1f87b74a9fa1`. Its browser run measured a 350 × 190 px daily chart, eight 12 px labels and five bounded, non-overlapping hour ticks. This follows the parent-operated check at a 375 px document width; those are separate browser environments.

The updated [23.28-second recording](../evidence/ci/46338852358/browser-workflow.mp4), [original browser artifact manifest](../evidence/ci/46338852358/manifest.json), [checks](../evidence/ci/46338852358/actual-browser-workflow/checks.json) and [run metadata](../evidence/ci/46338852358/run.json) are retained. The compatibility recording preserves all 582 frames and their presentation times; [conversion evidence](../evidence/ci/46338852358/video-conversion.json) records the lossy encoding. The original WebM and trace remain in the artifact directory. The two native job outcomes are recorded, but their new artifact payloads were not copied for this UI follow-up. Earlier native evidence below remains intact.

<details>
<summary>Updated hosted mobile screenshot</summary>

![Responsive daily profile with readable axis labels](../evidence/ci/46338852358/actual-browser-workflow/mobile.png)

</details>

## Initial native qualification

[GitHub Actions run 46336847062](https://github.com/Michaelhoang8/thermal-commons/actions/runs/46336847062) completed all three jobs successfully for commit `199ac08760a94eb1e36d10dc66df802887397c0d`:

| Job | Actual scope |
| --- | --- |
| Windows 2022 | Source checks, 24 Python / 11 JavaScript tests, retained-data oracle, newly executed EnergyPlus baseline, fresh-output oracle and real native recovery drill |
| Ubuntu 24.04 | The same native qualification using the pinned Linux EnergyPlus runtime |
| Chromium / Playwright 1.58.0 | Calendar and keyboard selection, real custom simulation, verified JSON/CSV downloads, identical-input reuse, cancellation, mobile layout and original solver comparison |

The [original run metadata](../evidence/ci/46336847062/run.json) records the job outcomes and GitHub artifact ZIP digests. The parent downloaded those ZIPs and checked them against the reported digests. Their extracted files are preserved byte-for-byte under the three original artifact names; [the retention manifest](../evidence/ci/46336847062/manifest.json) binds every retained file.

## Recording and screenshots

The hosted browser recording is [available as MP4](../evidence/ci/46336847062/browser-workflow.mp4), with the [original WebM](../evidence/ci/46336847062/actual-browser-workflow/video/a0069e1f0bb33d775915d33f6923245c.webm) and [trace](../evidence/ci/46336847062/actual-browser-workflow/trace.zip) preserved. The MP4 is a compatibility transcode, not a new capture. It retains all 506 frames, their presentation times, 1280 × 720 dimensions and 20.24-second duration, without cuts, speed changes or overlays. Encoding changes pixels; it is not described as a lossless copy. Exact probes, commands and hashes are in [video-conversion.json](../evidence/ci/46336847062/video-conversion.json).

The original hosted mobile image revealed that a fixed SVG viewBox reduced day-profile label sizes on narrow layouts. A later frontend-only correction uses the actual display width while retaining a 190 px plot height. [The separate local follow-up](../evidence/mobile-dayprofile-browser.json) confirms 12 px labels, bounded non-overlapping ticks and no page overflow; [its capture](screenshots/mobile-dayprofile.jpg) follows the correction. Original hosted artifacts below remain byte-identical and are not relabeled as corrected captures. Hosted assertions for this geometry were added, with their execution status recorded in subsequent workflow runs.

![Hosted calendar check](../evidence/ci/46336847062/actual-browser-workflow/calendar.png)

<details>
<summary>Other hosted workflow captures</summary>

![Hosted diagnostics inspection](../evidence/ci/46336847062/actual-browser-workflow/diagnostics.png)

![Hosted cancellation check](../evidence/ci/46336847062/actual-browser-workflow/cancelled.png)

![Hosted mobile layout](../evidence/ci/46336847062/actual-browser-workflow/mobile.png)

</details>

## What can be rechecked from the retained upload

The hosted workflow executed the full independent CSV/SQLite reconciliation before uploading artifacts. Its original pass reports are retained. The upload retained each new native run's report, manifest, error/end diagnostics and stdout, **but not its raw meter CSV, general CSV, input model, weather copy or SQLite database**. Therefore local retention checks do not claim a second full raw-output reconciliation of these hosted runs.

[Retention verification](../evidence/ci/46336847062/retention-verification.json) instead checks the available report and diagnostic bytes against their native manifest, current analytical source bindings, original CI oracle/run IDs, all 42 hourly-series lengths, and recomputed totals from the retained report. It also checks successful recovery records and the browser's original download-verification result. Small cross-platform floating differences are retained rather than replaced with local Windows values. The full local native artifacts remain available for the four bundled scenarios and the parent-operated custom run download.

This evidence establishes execution, accounting and workflow checks for the recorded commit. It does not establish building-physics accuracy, measured savings or professional audit qualification.
