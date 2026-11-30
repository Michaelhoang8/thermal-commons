# Explain the project

“I built a local analysis workbench around the actual EnergyPlus simulator. I started with a published DOE reference office and Canadian government typical-year weather for Calgary. I retained the original inputs and documented the adaptation instead of calling it a real monitored building. The interface lets me inspect every hour, compare scenarios and trace values to native outputs. An interesting result is that reducing lighting electricity increases gas heating because internal heat gain falls. I also built an independent CSV/SQLite accounting verifier and real process-recovery checks, so cancellation or failure cannot replace an accepted result.”

**Where did the data come from?** The office IDF is distributed with EnergyPlus 26.2.0 and pinned to a full commit. Calgary weather is NRCan CWEC 2023, station 3031092. Original EPW/design-day files were downloaded from a Government of Canada host with licences and exact hashes retained. They are not synthetic observations.

**What is a typical year?** The publisher selects twelve representative months from different years and smooths their boundaries. This file draws from nine years. The simulation has a declared non-leap Sunday-start schedule and fixed standard time. It is not measured weather for 2017 or 2023.

**What changed in the reference?** Calgary location/design days, annual execution and calendar, removal of U.S. holidays/tariffs, an explicit common compressor/economizer control assumption, then bounded lighting and infiltration factors. Original under-slab temperatures remain an explicit limitation; they are not replaced with incompatible undisturbed-ground values.

**How was it validated?** Complete hour coverage, units, source/model bindings and exact CSV/SQLite agreement. Separately implemented code recomputes sums and conservation, checks native annual tables within printed precision, and verifies direct lighting scaling. These establish accounting and provenance, not physical calibration against utility bills.

**Why does heating rise?** Lower lighting emits less heat inside. Gas heating supplies more of the remaining load. Each scenario also autosizes under the same design-day protocol, so the comparison is between design alternatives rather than unchanged installed equipment.

**What happens on interruption?** A unique stage becomes accepted only after checks. Cancellation and publication share one lock. A private pipe lets the worker detect service-owner death and kill/reap its exact native child. The qualification drill uses real process death, not only mocked return codes.

**What are the limits?** This is a U.S. reference, not a current Canadian site survey. Two native warnings remain, including a psychrometric range warning, and the ground boundary is not calibrated. Engineering use needs further physical-model investigation and measured data. I do not claim CEM/PEng status, field-audit experience or verified real-building savings.

The expired Egis Toronto role motivates modeling, analysis and reproducibility. Its experienced/professional requirements are a stretch reference, not qualifications conferred by this repository.
