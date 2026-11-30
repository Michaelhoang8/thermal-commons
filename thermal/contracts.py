"""Strict request and identity primitives; no uploaded executable model content."""

import hashlib
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODEL_YEAR = 2017  # A declared non-leap, Sunday-start schedule; not the weather's year.
VERSION = "26.2.0"
METERS = (
    "Electricity:Facility",
    "NaturalGas:Facility",
    "InteriorLights:Electricity",
    "ExteriorLights:Electricity",
    "InteriorEquipment:Electricity",
    "Fans:Electricity",
    "Cooling:Electricity",
    "Heating:Electricity",
    "Pumps:Electricity",
    "Heating:NaturalGas",
    "WaterSystems:NaturalGas",
)
VARIABLES = (
    "Site Outdoor Air Drybulb Temperature",
    "Zone Mean Air Temperature",
    "Zone Infiltration Sensible Heat Loss Energy",
    "Zone Infiltration Sensible Heat Gain Energy",
    "Zone Heating Setpoint Not Met While Occupied Time",
    "Zone Cooling Setpoint Not Met While Occupied Time",
)
SCENARIOS = {
    "baseline": {"lighting": 1.0, "infiltration": 1.0},
    "lighting": {"lighting": 0.75, "infiltration": 1.0},
    "envelope": {"lighting": 1.0, "infiltration": 0.6},
    "combined": {"lighting": 0.75, "infiltration": 0.6},
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


def decode(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("Duplicate JSON key")
            result[key] = value
        return result

    def bad(_):
        raise ValueError("Nonfinite JSON value")

    try:
        return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad)
    except (UnicodeError, RecursionError, json.JSONDecodeError) as error:
        raise ValueError("Malformed JSON") from error


def scenario(value):
    if not isinstance(value, dict) or set(value) != {"lighting", "infiltration"}:
        raise ValueError("Scenario requires exactly lighting and infiltration factors")
    result = {}
    for key, lower, upper in (("lighting", 0.4, 1.2), ("infiltration", 0.3, 1.2)):
        x = value[key]
        if type(x) not in (int, float) or not lower <= x <= upper or not math.isfinite(x):
            raise ValueError(f"{key} factor must be finite and within {lower}–{upper}")
        if abs(x * 100 - round(x * 100)) > 1e-8:
            raise ValueError("Factors use at most two decimal places")
        result[key] = round(float(x), 2)
    return result


def _disk_implementation():
    paths = [
        ROOT / "thermal" / name
        for name in ("contracts.py", "model.py", "report.py", "engine.py", "cli.py")
    ]
    return {
        p.relative_to(ROOT).as_posix(): sha(p.read_bytes().replace(b"\r\n", b"\n")) for p in paths
    }


_LOADED_IMPLEMENTATION = _disk_implementation()


def implementation():
    current = _disk_implementation()
    if current != _LOADED_IMPLEMENTATION:
        raise ValueError("Analytical source changed after import; restart the owning process")
    return dict(_LOADED_IMPLEMENTATION)


def source_snapshot():
    manifest_raw = (ROOT / "sources/manifest.json").read_bytes()
    manifest = decode(manifest_raw)
    blobs = {}
    for name, entry in manifest["files"].items():
        path = (ROOT / "sources" / name).resolve()
        if not path.is_relative_to((ROOT / "sources").resolve()):
            raise ValueError("Invalid source path")
        raw = path.read_bytes()
        if len(raw) != entry["bytes"] or sha(raw) != entry["sha256"]:
            raise ValueError(f"Source integrity failure: {name}")
        blobs[name] = raw
    return manifest, blobs
