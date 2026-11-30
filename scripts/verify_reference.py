"""Independent stdlib accounting oracle. No thermal package or report helpers imported.

This validates input changes, output accounting and source provenance; it is not
an independent building-physics simulator or a certification of model accuracy.
"""

from contextlib import closing
import argparse
import csv
from datetime import datetime, timedelta
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import sqlite3
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PINS = {
    "model/SmallOffice.idf": "51915cfb9b6569d4bef230f9cc46de0585c745be05926363817185b4fe2af1a4",
    "weather/Calgary.epw": "b1c1a7d73233f1a9277de481048bbe2a1201de77b3d1c49137612e6e0dc3d847",
    "weather/Calgary.ddy": "c28701b1daed0330d890295063a0e7703bd59f3a3cf4d9e03a0164d345b078dc",
}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return json.dumps(
        value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    ).encode()


def close(a, b, tolerance=1e-8):
    if not math.isfinite(a) or not math.isfinite(b) or abs(a - b) > max(tolerance, abs(b) * 1e-12):
        raise AssertionError(f"Numeric disagreement: {a!r} vs {b!r}")


def verify(directory, downloaded=None, exported_csv=None):
    directory = Path(directory)
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    report = json.loads(gzip.decompress((directory / "report.json.gz").read_bytes()))
    assert digest(encoded(manifest["identity"])) == manifest["run_id"] == report["run_id"]
    assert manifest["identity"] == report["identity"]
    assert report["parameters"] == manifest["identity"]["parameters"]
    for name, expected in PINS.items():
        assert digest((ROOT / "sources" / name).read_bytes()) == expected
        assert report["identity"]["source_files"][name] == expected
    conversion_raw = (ROOT / "sources/converted/manifest.json").read_bytes()
    assert digest(conversion_raw) == report["identity"]["conversion_sha256"]
    conversion = json.loads(conversion_raw)
    assert conversion["source_files"] == {
        key: PINS[key] for key in ("model/SmallOffice.idf", "weather/Calgary.ddy")
    }
    for name, entry in conversion["files"].items():
        converted_bytes = (ROOT / "sources/converted" / name).read_bytes()
        assert len(converted_bytes) == entry["bytes"] and digest(converted_bytes) == entry["sha256"]
    for name, expected in report["identity"]["implementation"].items():
        assert digest((ROOT / name).read_bytes().replace(b"\r\n", b"\n")) == expected, name
    raw = {}
    for name, entry in manifest["files"].items():
        compressed = (directory / name).read_bytes()
        assert len(compressed) == entry["bytes"] and digest(compressed) == entry["sha256"]
        body = gzip.decompress(compressed)
        raw[name.removesuffix(".gz")] = body
        if "raw_sha256" in entry:
            assert digest(body) == entry["raw_sha256"] and len(body) == entry["raw_bytes"]
    assert raw["weather.epw"] == (ROOT / "sources/weather/Calgary.epw").read_bytes()
    weather = list(csv.reader(io.StringIO(raw["weather.epw"].decode("utf-8-sig"))))
    assert len(weather) == 8768 and weather[0][5] == "3031092" and float(weather[0][8]) == -7
    sequence = []
    for i in range(8760):
        d = datetime(2017, 1, 1) + timedelta(hours=i)
        sequence.append(f"{d.month:02}/{d.day:02}  {d.hour + 1:02}:00:00")
        r = weather[i + 8]
        assert len(r) == 35 and tuple(map(int, r[1:5])) == (d.month, d.day, d.hour + 1, 0)
    assert report["hour_labels"] == sequence and report["hours"] == 8760
    model = json.loads(raw["input.epJSON"])
    reference = json.loads(
        (ROOT / "sources/converted/reference.epJSON").read_text(encoding="utf-8")
    )
    assert digest(raw["input.epJSON"]) == report["identity"]["input_sha256"]
    assert model["RunPeriod"]["Annual"]["begin_year"] == 2017
    assert not any(k.startswith(("RunPeriodControl:", "UtilityCost:")) for k in model)
    assert len(model["SizingPeriod:DesignDay"]) == 2
    assert sorted(
        v["maximum_dry_bulb_temperature"] for v in model["SizingPeriod:DesignDay"].values()
    ) == [-27.0, 28.8]
    assert (
        model["Site:GroundTemperature:BuildingSurface"]
        == reference["Site:GroundTemperature:BuildingSurface"]
    )
    for name, light in model["Lights"].items():
        close(
            light["watts_per_floor_area"],
            reference["Lights"][name]["watts_per_floor_area"] * report["parameters"]["lighting"],
        )
    for name, item in model["ZoneInfiltration:DesignFlowRate"].items():
        original = reference["ZoneInfiltration:DesignFlowRate"][name]
        factor = 1 if name == "Attic_Infiltration" else report["parameters"]["infiltration"]
        for key in ("air_changes_per_hour", "flow_rate_per_exterior_surface_area"):
            if key in original:
                close(item[key], original[key] * factor)
    reader = csv.DictReader(io.StringIO(raw["eplusout.csv"].decode()))
    columns = {name: [] for name in reader.fieldnames if name != "Date/Time"}
    for i, row in enumerate(reader):
        assert row["Date/Time"].strip() == sequence[i]
        for name in columns:
            value = float(row[name])
            assert math.isfinite(value)
            columns[name].append(value)
    assert i + 1 == 8760
    values_checked = 0
    for name, entry in report["series"].items():
        if name in report["totals_kwh"]:
            assert entry["unit"] == "J"
        values = columns[f"{name} [{entry['unit']}](Hourly)"]
        assert len(entry["values"]) == 8760
        for a, b in zip(entry["values"], values, strict=True):
            close(a, b)
            values_checked += 1
    assert len(report["series"]) == len(columns)
    # Independent native meter CSV is checked separately, not just eplusout.csv.
    meter_reader = csv.DictReader(io.StringIO(raw["eplusmtr.csv"].decode()))
    for i, row in enumerate(meter_reader):
        assert row["Date/Time"].strip() == sequence[i]
        for name in meter_reader.fieldnames[1:]:
            close(float(row[name]), columns[name][i])
            values_checked += 1
    assert i + 1 == 8760
    meter_totals = {
        name: math.fsum(column)
        for name, column in columns.items()
        if name.endswith(" [J](Hourly)") and name.split(" [")[0] in report["totals_kwh"]
    }
    for name, total in meter_totals.items():
        close(report["totals_kwh"][name.split(" [")[0]], total / 3_600_000)
    conservation = {}
    for fuel in ("Electricity", "NaturalGas"):
        facility = columns[f"{fuel}:Facility [J](Hourly)"]
        parts = [v for k, v in columns.items() if k.endswith(f":{fuel} [J](Hourly)")]
        residual = max(abs(facility[i] - math.fsum(p[i] for p in parts)) for i in range(8760))
        assert residual < 1e-5
        conservation[fuel] = residual
    with tempfile.TemporaryDirectory(prefix="thermal-reference-") as temp:
        db_path = Path(temp) / "native.sqlite"
        db_path.write_bytes(raw["eplusout.sql"])
        with closing(sqlite3.connect(db_path.as_uri() + "?mode=ro", uri=True)) as db:
            assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            entries = db.execute(
                "SELECT ReportDataDictionaryIndex,IsMeter,KeyValue,Name,Units FROM ReportDataDictionary"
            ).fetchall()
            for ident, meter, key, name, unit in entries:
                column = f"{name if meter else str(key) + ':' + name} [{unit}](Hourly)"
                points = db.execute(
                    "SELECT TimeIndex,Value FROM ReportData WHERE ReportDataDictionaryIndex=? ORDER BY TimeIndex",
                    (ident,),
                ).fetchall()
                assert len(points) == 8760
                for i, (time_id, value) in enumerate(points):
                    assert time_id == i + 1
                    close(value, columns[column][i])
                    values_checked += 1
            for fuel, label in (("Electricity", "Electricity"), ("NaturalGas", "Natural Gas")):
                printed, unit = db.execute(
                    "SELECT Value,Units FROM TabularDataWithStrings WHERE TableName='End Uses' AND RowName='Total End Uses' AND ColumnName=?",
                    (label,),
                ).fetchone()
                assert unit == "GJ"
                assert (
                    abs(float(printed) - math.fsum(columns[f"{fuel}:Facility [J](Hourly)"]) / 1e9)
                    <= 0.00500001
                )
            zone_area = db.execute(
                "SELECT sum(FloorArea) FROM Zones WHERE ZoneName != 'ATTIC'"
            ).fetchone()[0]
            close(zone_area, 511.1574)
    if downloaded:
        assert json.loads(Path(downloaded).read_text(encoding="utf-8")) == report
    if exported_csv:
        with Path(exported_csv).open(encoding="utf-8", newline="") as stream:
            reader = csv.DictReader(stream)
            assert set(reader.fieldnames) == {
                "model_hour_ending",
                *[k.removesuffix("(Hourly)") for k in columns],
            }
            for i, row in enumerate(reader):
                assert row["model_hour_ending"] == sequence[i]
                for name in columns:
                    close(float(row[name.removesuffix("(Hourly)")]), columns[name][i])
            assert i + 1 == 8760
    return {
        "run_id": report["run_id"],
        "passed": True,
        "hours": 8760,
        "series": len(columns),
        "numeric_values_checked": values_checked,
        "conditioned_area_m2": zone_area,
        "conservation_max_abs_j": conservation,
        "totals_kwh": report["totals_kwh"],
        "native_warnings": report["diagnostics"]["warning_count"],
        "source_month_years": sorted({int(r[0]) for r in weather[8:]}),
        "download_json_compared": bool(downloaded),
        "download_csv_compared": bool(exported_csv),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", nargs="?", type=Path)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--csv", type=Path)
    parser.add_argument(
        "--output", type=Path, default=ROOT / "evidence/independent-reconciliation.json"
    )
    args = parser.parse_args()
    directories = [args.directory] if args.directory else sorted((ROOT / "data/runs").iterdir())
    results = [verify(path, args.report, args.csv) for path in directories]
    if len(results) == 4:
        # The same authored lighting schedule implies this exact direct-end-use ratio.
        baseline = next(
            x
            for x in results
            if json.loads(
                gzip.decompress((ROOT / "data/runs/baseline/report.json.gz").read_bytes())
            )["run_id"]
            == x["run_id"]
        )
        lighting = next(
            x
            for x in results
            if json.loads(
                gzip.decompress((ROOT / "data/runs/lighting/report.json.gz").read_bytes())
            )["run_id"]
            == x["run_id"]
        )
        close(
            lighting["totals_kwh"]["InteriorLights:Electricity"]
            / baseline["totals_kwh"]["InteriorLights:Electricity"],
            0.75,
            1e-12,
        )
    outcome = {
        "method": "Independent stdlib raw-source, CSV, native SQLite and input-change reconciliation; no simulation-package helpers imported",
        "verifier_sha256": digest(Path(__file__).read_bytes().replace(b"\r\n", b"\n")),
        "results": results,
        "limits": "Accounting/provenance verification, not an independent physics simulation or measured energy-savings validation.",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(outcome, indent=2) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "passed": True,
                "runs": len(results),
                "numeric_values_checked": sum(x["numeric_values_checked"] for x in results),
            }
        )
    )


if __name__ == "__main__":
    main()
