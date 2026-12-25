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

Leckerli One and M PLUS Rounded 1c, under the SIL Open Font License, with the licence files beside them.

## The heat pump page

- `warm/weather.json`: hourly outdoor temperatures, to the nearest half degree. Calgary is this repo's CWEC file. Chicago, Golden and San Francisco are TMY3 files that ship with EnergyPlus, from the US Department of Energy.
- `warm/tests.json`: 6,093 cold-climate results for air-to-water heat pumps, read from the Heat Pump Keymark sheets in [hplib](https://github.com/FZJ-IEK3-VSA/hplib) (data CC BY 4.0, FZJ-IEK3-VSA). `warm/pack.py` picks out the complete ones and drops repeats. Nothing in them is changed.
- Hours at each temperature in the lab's cold year: EN 14825, colder climate.
- Starting numbers on the page: Alberta's 2025 to 2026 default electricity rate, 12.02 cents; a two-year gas rate of $4.57 a gigajoule; grid intensity of 335 g a kWh for 2024 from [alberta.ca](https://www.alberta.ca/albertas-greenhouse-gas-emissions-reduction-performance), quoting the National Inventory Report. All looked up on 25 December 2026. Natural gas is taken as 50.3 kg of CO2 a gigajoule.

## Not covered

Building audits, credentialed engineering work and measured M&V are not demonstrated by this repository.
