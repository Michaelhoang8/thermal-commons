"""Retrieve the bounded original model and government weather; retain exact bytes."""

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
COMMIT = "4bd7a1f26fb749a83257855aba6760e26c8a3c8f"
MODEL = f"https://raw.githubusercontent.com/NatLabRockies/EnergyPlus/{COMMIT}/"
WEATHER = "https://www.download-telecharger.services.geo.ca/pub/nrcan_rncan/Solar-energy_Energie-solaire/CWEC_2023/"
STATION = "CAN_AB_CALGARY-INTL-A_3031092_CWEC"
FILES = {
    "model/SmallOffice.idf": MODEL + "testfiles/RefBldgSmallOfficeNew2004_Chicago.idf",
    "model/EnergyPlus-LICENSE.txt": MODEL + "LICENSE.txt",
    **{
        f"weather/Calgary.{ext}": WEATHER + f"AB/3031092/{STATION}.{ext}"
        for ext in ("epw", "ddy", "stat")
    },
    "weather/TMY_File_Descriptions.pdf": WEATHER + "TMY_File_Descriptions.pdf",
    "weather/Format_of_CWEC_TMY_and_TDY_Files.pdf": WEATHER
    + "Format_of_CWEC_TMY_and_TDY_Files.pdf",
    "weather/open-government-licence.html": "https://open.canada.ca/en/open-government-licence-canada",
}


def main():
    directory = ROOT / "sources"
    previous_path = directory / "manifest.json"
    previous = (
        json.loads(previous_path.read_text(encoding="utf-8")) if previous_path.exists() else None
    )
    entries = {}
    for relative, url in FILES.items():
        path = directory / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            request = urllib.request.Request(
                url, headers={"User-Agent": "ThermalCommonsSource/1.0"}
            )
            with urllib.request.urlopen(request, timeout=90) as response:
                raw = response.read(8_000_001)
            if len(raw) > 8_000_000:
                raise ValueError("Source exceeds acquisition bound")
            path.write_bytes(raw)
        raw = path.read_bytes()
        item = {
            "url": url,
            "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(),
        }
        if previous and previous["files"].get(relative) != item:
            raise ValueError(f"Pinned source changed: {relative}")
        entries[relative] = item
        print(relative, len(raw), item["sha256"], flush=True)
    receipt = {
        "schema": 1,
        "retrieved_at": previous["retrieved_at"]
        if previous
        else datetime.now(timezone.utc).isoformat(),
        "energyplus_commit": COMMIT,
        "weather_station": "3031092",
        "weather_dataset": "NRCan CWEC 2023 typical meteorological year",
        "catalogue_url": "https://open.canada.ca/data/en/dataset/55438acb-aa67-407a-9fdb-1cb21eb24e28",
        "weather_license": "Open Government Licence - Canada",
        "files": entries,
    }
    previous_path.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
