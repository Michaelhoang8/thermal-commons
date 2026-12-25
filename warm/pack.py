"""Get the weather and the pump tests ready: python warm/pack.py path/to/hplib path/to/EnergyPlus/weather

Weather comes from this repo's Calgary file and three that ship with EnergyPlus. The pump tests are the lab sheets
that hplib collected from the Heat Pump Keymark scheme.
"""

import base64
import csv
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
NAMES = {
    "002": "rated", "003": "scop", "004": "biv", "005": "tol", "008": "p-7", "009": "c-7", "010": "p2", "011": "c2",
    "012": "p7", "013": "c7", "014": "p12", "015": "c12", "016": "pb", "017": "cb", "018": "pt", "019": "ct",
}  # fmt: skip
CITIES = {
    "Calgary": None,
    "Chicago": "USA_IL_Chicago-OHare.Intl.AP.725300_TMY3.epw",
    "Golden, Colorado": "USA_CO_Golden-NREL.724666_TMY3.epw",
    "San Francisco": "USA_CA_San.Francisco.Intl.AP.724940_TMY3.epw",
}


def sheets(folder):
    """Every air-to-water pump with a full set of results from the cold-climate test."""
    csv.field_size_limit(10**9)
    seen, out = set(), []
    for path in sorted((folder / "input/csv").glob("*.csv")):
        about, title, tests = {}, "", {}
        with open(path, encoding="utf-8", errors="replace", newline="") as file:
            for row in csv.reader(file):
                if len(row) < 7:
                    continue
                _, name, value, water, climate = row[:5]
                if name == "title":
                    title = value
                elif name in ("Type", "Manufacturer", "Refrigerant", "Date"):
                    about[name] = value.strip()
                elif (
                    name.startswith("EN14825_")
                    and climate == "2"
                    and name[8:] in NAMES
                    and water in "45"
                ):
                    tests.setdefault((title, water), {}).setdefault(NAMES[name[8:]], value)
        if about.get("Type") != "Outdoor Air/Water":
            continue
        for (title, water), test in tests.items():
            try:
                test = {k: float(v) for k, v in test.items()}
            except ValueError:
                continue
            key = (about["Manufacturer"], title, water)
            if (
                len(test) < len(NAMES)
                or key in seen
                or test["rated"] <= 0
                or test["tol"] > test["biv"]
            ):
                continue
            seen.add(key)
            out.append({"maker": about["Manufacturer"], "name": title, "water": int(water), **test})
    return out


def hours(path):
    lines = path.read_text(encoding="latin-1").splitlines()[8:]
    temps = [float(line.split(",")[6]) for line in lines]
    assert len(temps) == 8760
    # Half a degree is close enough, and fits in one byte.
    return base64.b64encode(bytes(int(round((t + 60) * 2)) for t in temps)).decode()


def main():
    tests = sheets(Path(sys.argv[1]))
    fields = ["tol", "biv", "ct", "cb", "c-7", "c2", "c7", "c12", "pt", "pb", "rated", "scop"]
    rows = [[t["maker"], t["name"], t["water"], *(t[f] for f in fields)] for t in tests]
    rows.sort(key=lambda r: (r[2], r[-1], r[0], r[1]))
    (HERE / "tests.json").write_text(
        '{"fields":' + json.dumps(["maker", "name", "water", *fields]) + ',"rows":[\n'
        + ",\n".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in rows) + "\n]}\n",
        encoding="utf-8", newline="\n",
    )  # fmt: skip
    weather = {
        city: hours(
            Path(sys.argv[2]) / name if name else HERE.parent / "sources/weather/Calgary.epw"
        )
        for city, name in CITIES.items()
    }
    (HERE / "weather.json").write_text(
        json.dumps(weather, indent=0) + "\n", encoding="utf-8", newline="\n"
    )
    print(len(rows), "tests")


if __name__ == "__main__":
    main()
