# Model and comparison contract

Thermal Commons executes EnergyPlus 26.2.0 against a derived DOE Small Office reference model and NRCan Calgary CWEC weather. This is a software and simulation qualification project. It does not represent an audited Calgary building, measured utility savings, code compliance, a professional engineering opinion, or calibrated prediction.

## Original inputs and declared adaptation

The original IDF comes from EnergyPlus commit `4bd7a1f26fb749a83257855aba6760e26c8a3c8f`, file `testfiles/RefBldgSmallOfficeNew2004_Chicago.idf`. It represents a U.S. new-construction reference office based on ASHRAE 90.1-2004. The conditioned floor area read from native geometry is **511.1574 m²**, across five zones; an attic is modeled separately. The U.S. reference construction and occupancy schedules are not asserted to match current Canadian practice.

The native converter creates epJSON from the retained original IDF. The `.ddy` file needs minimal `Building`, `GlobalGeometryRules` and `Version` objects to satisfy the converter. Those wrapper objects do not enter the building model. Conversion receipts bind exact original bytes, generated JSON, native executable and official release archive.

The application makes the following explicit changes:

- Replace Chicago location and design conditions with Calgary station 3031092 and the publisher's annual 99.6% heating dry-bulb / 0.4% cooling dry-bulb design days: −27.0°C / 28.8°C.
- Enable a complete annual weather simulation. Keep the reference six timesteps per hour and report hourly values.
- Use model year 2017, a non-leap Sunday-start schedule, with no holidays or daylight-saving rules. Remove the original U.S. special-day objects. The date labels are model schedule dates, not dates of measured weather.
- Remove the reference utility tariffs, emissions factors and their output requests. No prices, emissions or payback figures are inferred.
- Use an authored common control assumption: a 10°C outdoor compressor lockout and differential dry-bulb economizer. The unadapted reference controls produced repeated low-condenser and coil-frost warnings in Calgary; that diagnostic record is retained in `evidence/initial-reference-diagnostics.txt`. These settings are modeling assumptions, not a validated equipment selection.
- Retain original under-slab monthly temperatures explicitly. EPW undisturbed-ground temperatures are a different boundary condition and are not substituted for temperatures below a conditioned slab. Ground-model sensitivity is outside this study.
- Change only conditioned-zone lighting power density and infiltration coefficients for each requested scenario. The attic infiltration, ventilation, occupancy, plug loads, schedules, fabric and thermostat setpoints stay fixed.

## Scenario semantics

Lighting factors are 0.40–1.20 and infiltration factors 0.30–1.20, with at most two decimal places. Inputs must be finite JSON numbers, not booleans or strings. The interface cannot upload arbitrary IDF, epJSON, Python callbacks or weather files.

Each scenario independently autosizes HVAC using the same design conditions and sizing method. Equipment capacities are retained and inspectable. Consequently these are design alternatives, not a retrofit of a fixed installed HVAC system. Changing lighting changes internal heat gains; lower lighting electricity can increase gas heating. Reduced infiltration can also increase cooling. No monotonic total-energy reduction is assumed.

Natural-gas and electricity meters both report energy in joules. Displayed kWh uses `J / 3,600,000`; it does not equate the monetary, emissions or source-energy consequences of the fuels. The UI keeps the fuels separate.

## Weather and clock

NRCan **CWEC 2023** is a typical meteorological year, formed by selecting twelve representative months from CWEEDS and smoothing values near month boundaries. For this station the source months span nine years from 2000 to 2020. The designation is a dataset release, not a continuous observed year 2023. Publisher flags and original month years remain in the exact EPW source.

The EPW contains exactly 8,760 records with month/day/hour 1–24 and minute 0, fixed standard UTC−07. This is the weather-file simulation clock; it is not Alberta's current civil-time policy. `01/01 24:00` labels the interval ending at the end of January 1. No timezone library or inferred daylight-saving conversion is applied.

The EPW dry-bulb field is an hourly endpoint. EnergyPlus interpolates weather across its six sub-hour timesteps and reports an hourly mean. The app labels these separately. First-hour interpolation also follows the engine's warmup initialization, so the independent accounting oracle does not incorrectly demand equality between endpoint and averaged temperatures.

## Numerical acceptance and remaining warnings

Acceptance requires native exit 0, an explicit successful completion marker with no severe errors, one annual weather environment, exactly 8,760 ordered hourly records per output series, finite values, the complete expected meter inventory, and native SQLite integrity. Every CSV value is compared with its corresponding SQLite value. Facility energy must equal the sum of retained end-use meters within `1e-5 J` each hour. Annual totals must match the native summary's two-decimal GJ output within its `0.005 GJ` rounding precision.

The retained reference scenarios have **two native warnings**: the reference domestic-hot-water pump has zero nominal power, and one psychrometric calculation reports an out-of-range intermediate temperature. These are displayed and exported with their full native diagnostics. Passing accounting checks does not dismiss these warnings or establish physical model validity. In particular, the rare psychrometric warning warrants further model investigation before any engineering use.

EnergyPlus 26.2.0's retained `Simulations` SQLite row reports its completion booleans as false even after a successful process and final completion marker. Those fields are retained unchanged; acceptance uses the process result, final `.end` marker and complete reconciled outputs rather than rewriting the row or pretending it says true.

## References

- [Official EnergyPlus source and documentation](https://github.com/NatLabRockies/EnergyPlus/tree/v26.2.0).
- [DOE commercial reference buildings](https://www.energy.gov/cmei/buildings/new-construction-commercial-reference-buildings).
- [NRCan CWEC catalogue and Open Government Licence](https://open.canada.ca/data/en/dataset/55438acb-aa67-407a-9fdb-1cb21eb24e28).
- Publisher method and file descriptions are retained in `sources/weather/*.pdf`.
