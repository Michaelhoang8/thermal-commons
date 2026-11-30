"""Read native hourly outputs with explicit calendar, units and conservation checks."""

import csv
from datetime import datetime, timedelta
import io
import math
from pathlib import Path
import re
import sqlite3

from .contracts import METERS, MODEL_YEAR, source_snapshot


def weather():
    manifest, blobs = source_snapshot()
    rows = list(csv.reader(io.StringIO(blobs["weather/Calgary.epw"].decode("utf-8-sig"))))
    if (
        rows[0][:6] != ["LOCATION", "CALGARY INTL A", "AB", "CAN", "CWEEDS2023", "3031092"]
        or len(rows) != 8768
    ):
        raise ValueError("Wrong station or incomplete typical-year weather")
    points = []
    for index, row in enumerate(rows[8:]):
        stamp = datetime(MODEL_YEAR, 1, 1) + timedelta(hours=index)
        if len(row) != 35 or [int(row[1]), int(row[2]), int(row[3]), int(row[4])] != [
            stamp.month,
            stamp.day,
            stamp.hour + 1,
            0,
        ]:
            raise ValueError("Weather is not the exact complete hourly sequence")
        temperature = float(row[6])
        if not math.isfinite(temperature) or not -70 <= temperature <= 60:
            raise ValueError("Missing or implausible source dry-bulb value")
        points.append({"source_year": int(row[0]), "dry_bulb_c": temperature, "flags": row[5]})
    return {
        "station": rows[0][1],
        "station_id": rows[0][5],
        "latitude": float(rows[0][6]),
        "longitude": float(rows[0][7]),
        "standard_utc_offset": float(rows[0][8]),
        "elevation_m": float(rows[0][9]),
        "selected_months": rows[5][1],
        "hourly": points,
        "source_sha256": manifest["files"]["weather/Calgary.epw"]["sha256"],
    }


def extract(directory):
    directory = Path(directory)
    end = (directory / "eplusout.end").read_text(encoding="utf-8").strip()
    match = re.fullmatch(
        r"EnergyPlus Completed Successfully--\s+(\d+) Warning; 0 Severe Errors; Elapsed Time=.+",
        end,
    )
    if not match:
        raise ValueError("Native completion marker is missing or severe diagnostics occurred")
    db = sqlite3.connect((directory / "eplusout.sql").resolve().as_uri() + "?mode=ro", uri=True)
    try:
        if db.execute("PRAGMA quick_check").fetchone()[0] != "ok":
            raise ValueError("Native SQLite integrity check failed")
        environments = db.execute(
            "SELECT EnvironmentPeriodIndex,EnvironmentName,EnvironmentType FROM EnvironmentPeriods"
        ).fetchall()
        if len(environments) != 1 or environments[0][1:] != ("ANNUAL", 3):
            raise ValueError("Expected exactly one annual weather environment")
        times = db.execute(
            "SELECT TimeIndex,Year,Month,Day,Hour,Minute,Dst,Interval,IntervalType,EnvironmentPeriodIndex,WarmupFlag FROM Time ORDER BY TimeIndex"
        ).fetchall()
        if len(times) != 8760:
            raise ValueError("Annual output is incomplete")
        labels = []
        for i, row in enumerate(times):
            day = datetime(MODEL_YEAR, 1, 1) + timedelta(hours=i)
            expected = (
                i + 1,
                MODEL_YEAR,
                day.month,
                day.day,
                day.hour + 1,
                0,
                0,
                60,
                1,
                environments[0][0],
            )
            if row[:10] != expected or row[10] not in (None, 0):
                raise ValueError("Native hourly sequence/calendar/environment mismatch")
            labels.append(f"{day.month:02}/{day.day:02}  {day.hour + 1:02}:00:00")
        entries = db.execute(
            "SELECT ReportDataDictionaryIndex,IsMeter,KeyValue,Name,Units,ReportingFrequency FROM ReportDataDictionary ORDER BY ReportDataDictionaryIndex"
        ).fetchall()
        series = {}
        for ident, meter, key, name, unit, frequency in entries:
            if frequency != "Hourly":
                raise ValueError("Unexpected native reporting frequency")
            records = db.execute(
                "SELECT TimeIndex,Value FROM ReportData WHERE ReportDataDictionaryIndex=? ORDER BY TimeIndex",
                (ident,),
            ).fetchall()
            if len(records) != 8760 or any(
                t != i + 1 or not math.isfinite(value) for i, (t, value) in enumerate(records)
            ):
                raise ValueError("Missing, duplicate or nonfinite native observations")
            label = name if meter else f"{key}:{name}"
            if label in series:
                raise ValueError("Duplicate native series")
            series[label] = {
                "unit": unit,
                "meter": bool(meter),
                "values": [v for _, v in records],
            }
        if {name for name, value in series.items() if value["meter"]} != set(METERS):
            raise ValueError("Required meter inventory changed")
        if any(series[name]["unit"] != "J" for name in METERS):
            raise ValueError("Every facility and end-use meter must use joules")
        csv_max_error = 0.0
        with (directory / "eplusout.csv").open(encoding="utf-8", newline="") as stream:
            reader = csv.DictReader(stream)
            expected_headers = {
                f"{name} [{item['unit']}](Hourly)": name for name, item in series.items()
            }
            if set(reader.fieldnames or []) != {"Date/Time", *expected_headers}:
                raise ValueError("CSV/SQLite series differ")
            count = 0
            for index, row in enumerate(reader):
                if index >= 8760 or row["Date/Time"].strip() != labels[index]:
                    raise ValueError("CSV hour mismatch")
                for column, name in expected_headers.items():
                    value = float(row[column])
                    reference = series[name]["values"][index]
                    if not math.isfinite(value) or not math.isclose(
                        value, reference, rel_tol=1e-12, abs_tol=1e-8
                    ):
                        raise ValueError("Native CSV differs from SQLite")
                    csv_max_error = max(csv_max_error, abs(value - reference))
                count += 1
            if count != 8760:
                raise ValueError("CSV is incomplete")
        totals = {name: math.fsum(series[name]["values"]) / 3_600_000 for name in METERS}
        residuals = {}
        for fuel in ("Electricity", "NaturalGas"):
            facility = series[f"{fuel}:Facility"]
            if facility["unit"] != "J":
                raise ValueError("Meter unit must be joules")
            parts = [item["values"] for name, item in series.items() if name.endswith(":" + fuel)]
            maximum = max(
                abs(facility["values"][i] - math.fsum(part[i] for part in parts))
                for i in range(8760)
            )
            if maximum > 1e-5:
                raise ValueError("End-use conservation failed")
            residuals[fuel] = maximum
        annual = {}
        for fuel, column in (
            ("Electricity", "Electricity"),
            ("NaturalGas", "Natural Gas"),
        ):
            row = db.execute(
                "SELECT Value,Units FROM TabularDataWithStrings WHERE ReportName='AnnualBuildingUtilityPerformanceSummary' AND TableName='End Uses' AND RowName='Total End Uses' AND ColumnName=?",
                (column,),
            ).fetchall()
            if len(row) != 1 or row[0][1] != "GJ":
                raise ValueError("Missing independent annual table total")
            gj = float(row[0][0])
            exact_gj = totals[f"{fuel}:Facility"] * 0.0036
            if abs(gj - exact_gj) > 0.00500001:
                raise ValueError("Annual table differs beyond printed rounding precision")
            annual[fuel] = {"table_gj": gj, "hourly_gj": exact_gj}
        capacities = [
            {"type": t, "name": n, "description": d, "value": v, "unit": u}
            for t, n, d, v, u in db.execute(
                "SELECT CompType,CompName,Description,Value,Units FROM ComponentSizes WHERE CompType IN ('Coil:Cooling:DX:SingleSpeed','Coil:Heating:Fuel') ORDER BY CompType,CompName,Description"
            )
        ]
        zones = [
            {"name": n, "area_m2": a, "volume_m3": v}
            for n, a, v in db.execute(
                "SELECT ZoneName,FloorArea,Volume FROM Zones ORDER BY ZoneName"
            )
        ]
    finally:
        db.close()
    diagnostics = (directory / "eplusout.err").read_text(encoding="utf-8")
    return {
        "schema": 1,
        "model_year": MODEL_YEAR,
        "hours": 8760,
        "hour_labels": labels,
        "series": series,
        "totals_kwh": totals,
        "capacities": capacities,
        "zones": zones,
        "diagnostics": {
            "warning_count": int(match[1]),
            "severe_count": 0,
            "native_text": diagnostics,
            "completion": end,
        },
        "reconciliation": {
            "hourly_csv_sql_max_abs_error": csv_max_error,
            "end_use_max_abs_error_j": residuals,
            "annual": annual,
        },
    }
