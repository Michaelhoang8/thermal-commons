"""Explicit transformations of a pinned official model; original source stays intact."""

import copy
from .contracts import (
    ROOT,
    MODEL_YEAR,
    METERS,
    VARIABLES,
    decode,
    scenario,
    sha,
    source_snapshot,
)


def converted():
    receipt = decode((ROOT / "sources/converted/manifest.json").read_bytes())
    sources, _ = source_snapshot()
    if receipt["source_files"] != {
        k: v["sha256"]
        for k, v in sources["files"].items()
        if k in ("model/SmallOffice.idf", "weather/Calgary.ddy")
    }:
        raise ValueError("Converted model no longer binds original source")
    result = []
    for name in ("reference.epJSON", "design.epJSON"):
        raw = (ROOT / "sources/converted" / name).read_bytes()
        if sha(raw) != receipt["files"][name]["sha256"]:
            raise ValueError("Converted model integrity failure")
        result.append(decode(raw))
    return result


def build(parameters):
    parameters = scenario(parameters)
    reference, design = converted()
    model = copy.deepcopy(reference)
    model["Site:Location"] = design["Site:Location"]
    days = (
        "CALGARY INTL A Annual 99.6% Heating Dry-bulb",
        "CALGARY INTL A Annual 0.4% Cooling Dry-bulb",
    )
    model["SizingPeriod:DesignDay"] = {
        name: design["SizingPeriod:DesignDay"][name] for name in days
    }
    for key in list(model):
        if key.startswith(
            (
                "Output:",
                "OutputControl:",
                "UtilityCost:",
                "EnvironmentalImpactFactors",
                "FuelFactors",
                "RunPeriodControl:",
            )
        ):
            del model[key]
    for control in model["SimulationControl"].values():
        control["run_simulation_for_weather_file_run_periods"] = "Yes"
        control["run_simulation_for_sizing_periods"] = "No"
    for period in model["RunPeriod"].values():
        period.update(begin_year=MODEL_YEAR, end_year=MODEL_YEAR)
    # Authored common climate-control assumption, not a publisher claim of Canadian suitability.
    for coil in model["Coil:Cooling:DX:SingleSpeed"].values():
        coil["minimum_outdoor_dry_bulb_temperature_for_compressor_operation"] = 10.0
    for controller in model["Controller:OutdoorAir"].values():
        controller["economizer_control_type"] = "DifferentialDryBulb"
    for light in model["Lights"].values():
        light["watts_per_floor_area"] *= parameters["lighting"]
    for flow in model["ZoneInfiltration:DesignFlowRate"].values():
        if flow["zone_or_zonelist_or_space_or_spacelist_name"] == "Attic":
            continue
        key = (
            "air_changes_per_hour"
            if flow["design_flow_rate_calculation_method"] == "AirChanges/Hour"
            else "flow_rate_per_exterior_surface_area"
        )
        flow[key] *= parameters["infiltration"]
    model["Output:SQLite"] = {"SQL": {"option_type": "SimpleAndTabular"}}
    model["OutputControl:Files"] = {
        "Files": {"output_csv": "Yes", "output_eso": "No", "output_mtr": "No"}
    }
    model["OutputControl:Table:Style"] = {
        "Style": {"column_separator": "Comma", "unit_conversion": "None"}
    }
    model["Output:Table:SummaryReports"] = {
        "Summary": {
            "reports": [
                {"report_name": n}
                for n in (
                    "AnnualBuildingUtilityPerformanceSummary",
                    "EquipmentSummary",
                    "ComponentSizingSummary",
                )
            ]
        }
    }
    model["Output:Meter"] = {
        name: {"key_name": name, "reporting_frequency": "Hourly"} for name in METERS
    }
    model["Output:Variable"] = {
        name: {"key_value": "*", "variable_name": name, "reporting_frequency": "Hourly"}
        for name in VARIABLES
    }
    return model


def geometry(model):
    surfaces = model["BuildingSurface:Detailed"]
    floors = []
    for name, surface in surfaces.items():
        if surface["surface_type"] == "Floor" and surface["zone_name"] != "Attic":
            floors.append(
                {
                    "name": name,
                    "zone": surface["zone_name"],
                    "vertices": [
                        [
                            v["vertex_x_coordinate"],
                            v["vertex_y_coordinate"],
                            v["vertex_z_coordinate"],
                        ]
                        for v in surface["vertices"]
                    ],
                }
            )
    return floors
