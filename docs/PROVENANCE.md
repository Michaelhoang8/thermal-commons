# Sources, rights and distinctions

## Building and native engine

The reference IDF and exact licence are retained under `sources/model/`, pinned to EnergyPlus commit `4bd7a1f26fb749a83257855aba6760e26c8a3c8f`. EnergyPlus is funded by the U.S. Department of Energy and developed by its named contributors. Its licence contains redistribution, disclaimer, non-endorsement and EnergyPlus-name provisions; it is not relabeled as the app's MIT licence. The original model is unchanged.

Official portable EnergyPlus 26.2.0 archives are pinned by SHA-256 and byte length in `scripts/bootstrap_energyplus.py`. Runtime binaries are ignored and rehydratable. Their inventory is retained in each run identity. The model converter's generated files live under `sources/converted/`, with separate source and tool binding.

## Canadian weather

Weather is provided by Natural Resources Canada / Environment and Climate Change Canada through the Government of Canada CWEC catalogue, under the **Open Government Licence – Canada**. Source URL, retrieval time, bytes and SHA-256 appear in `sources/manifest.json`. The original Calgary station 3031092 EPW, design-day DDY, STAT and publisher format/method PDFs are retained. The exact public licence page is retained as provenance.

Contains information licensed under the Open Government Licence – Canada. No endorsement by the Government of Canada is implied.

CWEC is a selected and smoothed typical year, including processed/derived weather fields. It is not a contemporary weather forecast or a continuous monitored building/weather record. Raw flags and selected month years are preserved. Model schedule year 2017 is an explicit authored convention.

## Authored data

The factors, common climate-control adaptations, JSON contracts, deterministic fault fixtures, expected malformed requests and test mutations are authored by this project. They are not municipal records or measured retrofit outcomes. Native outputs are genuine local EnergyPlus execution of those authored scenarios against the cited reference inputs.

## Fonts

Gabarito and Recursive are locally bundled from pinned commits of Google Fonts. Exact hashes, URLs and sizes are in `web/fonts/manifest.json`; each original SIL Open Font License is retained. Recursive's `MONO` variation axis is used for numerical metadata.

## Job reference

The Egis Group **Energy Specialist – Buildings** primary employer page was inspected and explicitly marked expired. Its Toronto location, 5+ years of experience and professional qualification requirements make this an experienced stretch reference. `docs/job-source.json` records factual role mapping and the verification limit: no original publication date was established. Building audits, credentialed engineering work and measured M&V are not demonstrated by this repository.
