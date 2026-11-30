from contextlib import closing
import gzip
import http.client
import json
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

from thermal.contracts import ROOT, decode, implementation, scenario
from thermal.engine import Cancelled, execute, load
from thermal.model import build, converted
from thermal.report import extract, weather
from thermal.server import Server
from thermal.service import Service


BASELINE = ROOT / "data/runs/baseline"


class ContractTests(unittest.TestCase):
    def test_loaded_implementation_rejects_disk_drift(self):
        original = implementation()
        changed = dict(original)
        changed["thermal/model.py"] = "0" * 64
        with patch("thermal.contracts._disk_implementation", return_value=changed):
            with self.assertRaisesRegex(ValueError, "after import"):
                implementation()
        self.assertEqual(implementation(), original)

    def test_factors_are_bounded_decimal_numbers_not_boolean(self):
        for bad in (True, False, float("nan"), float("inf"), -1, 10**500, None, "0.75", 0.751):
            with self.subTest(bad=str(bad)[:30]), self.assertRaises(ValueError):
                scenario({"lighting": bad, "infiltration": 0.6})
        self.assertEqual(
            scenario({"lighting": 0.75, "infiltration": 0.6}),
            {"lighting": 0.75, "infiltration": 0.6},
        )

    def test_duplicate_nonfinite_trailing_json_rejected(self):
        for raw in (b'{"x":1,"x":2}', b'{"x":NaN}', b"{}{}", b'{"x":Infinity}'):
            with self.assertRaises(ValueError):
                decode(raw)

    def test_original_model_and_attic_remain_unchanged(self):
        original, _ = converted()
        modified = build({"lighting": 0.75, "infiltration": 0.6})
        self.assertEqual(
            modified["ZoneInfiltration:DesignFlowRate"]["Attic_Infiltration"],
            original["ZoneInfiltration:DesignFlowRate"]["Attic_Infiltration"],
        )
        for name, light in modified["Lights"].items():
            self.assertAlmostEqual(
                light["watts_per_floor_area"],
                original["Lights"][name]["watts_per_floor_area"] * 0.75,
            )
        self.assertEqual(
            original["Controller:OutdoorAir"]["PSZ-AC:1_OA_Controller"]["economizer_control_type"],
            "NoEconomizer",
        )
        self.assertEqual(modified["RunPeriod"]["Annual"]["begin_year"], 2017)
        self.assertNotIn("RunPeriodControl:DaylightSavingTime", modified)
        self.assertFalse(any(k.startswith("UtilityCost:") for k in modified))

    def test_weather_is_composite_complete_and_fixed_standard_time(self):
        result = weather()
        self.assertEqual(len(result["hourly"]), 8760)
        self.assertEqual(result["standard_utc_offset"], -7)
        self.assertEqual(len({x["source_year"] for x in result["hourly"]}), 9)
        self.assertEqual(result["hourly"][0]["dry_bulb_c"], -9.7)
        self.assertTrue(result["hourly"][0]["flags"])


class ArtifactTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name)
        for path in BASELINE.glob("*.gz"):
            (self.path / path.name.removesuffix(".gz")).write_bytes(
                gzip.decompress(path.read_bytes())
            )

    def tearDown(self):
        self.temp.cleanup()

    def test_native_outputs_reconcile(self):
        report = extract(self.path)
        self.assertEqual(report["hours"], 8760)
        self.assertEqual(report["reconciliation"]["hourly_csv_sql_max_abs_error"], 0)
        self.assertEqual(report["diagnostics"]["severe_count"], 0)
        self.assertGreater(report["diagnostics"]["warning_count"], 0)

    def test_deleted_native_hour_rejected(self):
        with closing(sqlite3.connect(self.path / "eplusout.sql")) as db, db:
            db.execute("DELETE FROM Time WHERE TimeIndex=8760")
        with self.assertRaisesRegex(ValueError, "incomplete"):
            extract(self.path)

    def test_duplicate_native_observation_rejected(self):
        with closing(sqlite3.connect(self.path / "eplusout.sql")) as db, db:
            db.execute(
                "INSERT INTO ReportData(TimeIndex,ReportDataDictionaryIndex,Value) SELECT TimeIndex,ReportDataDictionaryIndex,Value FROM ReportData LIMIT 1"
            )
        with self.assertRaisesRegex(ValueError, "duplicate"):
            extract(self.path)

    def test_csv_numeric_mutation_rejected(self):
        path = self.path / "eplusout.csv"
        rows = path.read_text(encoding="utf-8").splitlines()
        fields = rows[1].split(",")
        fields[1] = "99.5"
        rows[1] = ",".join(fields)
        path.write_text("\n".join(rows), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "differs"):
            extract(self.path)

    def test_false_success_or_severe_completion_rejected(self):
        (self.path / "eplusout.end").write_text(
            "EnergyPlus Completed Successfully-- 0 Warning; 1 Severe Errors; Elapsed Time=1sec"
        )
        with self.assertRaisesRegex(ValueError, "completion"):
            extract(self.path)

    def test_changed_meter_unit_rejected(self):
        with closing(sqlite3.connect(self.path / "eplusout.sql")) as db, db:
            db.execute(
                "UPDATE ReportDataDictionary SET Units='kWh' WHERE Name='Electricity:Facility'"
            )
        with self.assertRaises(ValueError):
            extract(self.path)

    def test_report_and_archive_hashes_are_enforced(self):
        target = self.path / "accepted"
        shutil.copytree(BASELINE, target)
        path = target / "eplusout.sql.gz"
        path.write_bytes(path.read_bytes() + b"damage")
        with self.assertRaisesRegex(ValueError, "integrity"):
            load(target)

    def test_null_or_partial_manifest_inventory_rejected(self):
        target = self.path / "accepted"
        shutil.copytree(BASELINE, target)
        path = target / "manifest.json"
        original = json.loads(path.read_text(encoding="utf-8"))
        for files in (None, {}, [], {"report.json.gz": original["files"]["report.json.gz"]}):
            path.write_text(json.dumps(original | {"files": files}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "manifest"):
                load(target)


class OwnershipTests(unittest.TestCase):
    def test_state_directory_has_one_live_owner(self):
        with tempfile.TemporaryDirectory() as temp:
            first = Service(temp)
            try:
                with self.assertRaisesRegex(RuntimeError, "live service owner"):
                    Service(temp)
                self.assertEqual(len(first.entries), 4)
            finally:
                first.close()
            second = Service(temp)
            self.assertEqual(len(second.entries), 4)
            second.close()

    def test_restart_reconciles_accepted_rename_before_job_receipt(self):
        report, _ = load(BASELINE)
        with tempfile.TemporaryDirectory() as temp:
            state = Path(temp)
            target = state / "accepted" / report["run_id"]
            shutil.copytree(BASELINE, target)
            jobs = state / "jobs"
            jobs.mkdir()
            job = {
                "id": "a" * 32,
                "state": "running",
                "run_id": report["run_id"],
                "identity": report["identity"],
            }
            (jobs / (job["id"] + ".json")).write_text(json.dumps(job), encoding="utf-8")
            service = Service(state)
            self.assertEqual(service.get_job(job["id"])["state"], "completed")
            self.assertIn("recovery", service.get_job(job["id"]))
            service.close()
            job["identity"] = {"different": "identity"}
            (jobs / (job["id"] + ".json")).write_text(json.dumps(job), encoding="utf-8")
            service = Service(state)
            self.assertEqual(service.get_job(job["id"])["state"], "interrupted")
            service.close()

    def test_timeout_kills_and_reaps_exact_child(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaisesRegex(RuntimeError, "deadline"):
                execute(
                    [sys.executable, "-c", "import time; time.sleep(10)"],
                    temp,
                    threading.Event(),
                    timeout=0.15,
                )
            self.assertTrue((Path(temp) / "process.json").exists())
            measured = execute(
                [sys.executable, "-c", "print('next worker succeeds')"], temp, threading.Event()
            )
            self.assertEqual(measured["native_returncode"], 0)

    def test_cancel_before_launch_has_no_process(self):
        with tempfile.TemporaryDirectory() as temp:
            cancel = threading.Event()
            cancel.set()
            with self.assertRaises(Cancelled):
                execute(
                    [sys.executable, "-c", "raise RuntimeError('must not launch')"], temp, cancel
                )
            self.assertFalse((Path(temp) / "process.json").exists())

    def test_cancel_active_child_keeps_no_running_process(self):
        with tempfile.TemporaryDirectory() as temp:
            cancel = threading.Event()
            timer = threading.Timer(0.2, cancel.set)
            timer.start()
            try:
                with self.assertRaises(Cancelled):
                    execute([sys.executable, "-c", "import time;time.sleep(10)"], temp, cancel)
            finally:
                timer.join()
            self.assertTrue((Path(temp) / "process.json").exists())


class HttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.service = Service(cls.temp.name)
        cls.server = Server(("127.0.0.1", 0), cls.service)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()
        cls.service.close()
        cls.temp.cleanup()

    def request(self, method, path, body=None, headers=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        try:
            connection.request(method, path, body, headers or {})
            response = connection.getresponse()
            return response.status, dict(response.getheaders()), response.read()
        finally:
            connection.close()

    def test_host_origin_and_malformed_json_fail_closed(self):
        self.assertEqual(
            self.request("GET", "/api/meta", headers={"Host": "attacker.invalid"})[0], 400
        )
        self.assertEqual(
            self.request(
                "POST",
                "/api/jobs",
                b"{}",
                {"Origin": "https://attacker.invalid", "Content-Type": "application/json"},
            )[0],
            400,
        )
        self.assertEqual(
            self.request(
                "POST",
                "/api/jobs",
                b'{"lighting":1,"lighting":0.5,"infiltration":1}',
                {"Content-Type": "application/json"},
            )[0],
            400,
        )

    def test_metadata_has_real_native_runs(self):
        status, _, body = self.request("GET", "/api/meta")
        self.assertEqual(status, 200)
        meta = json.loads(body)
        self.assertEqual(len(meta["runs"]), 4)
        self.assertEqual(meta["weather"]["station_id"], "3031092")

    def test_transformed_legacy_head_matches_get(self):
        get_status, get_headers, body = self.request("GET", "/legacy/")
        head_status, head_headers, head_body = self.request("HEAD", "/legacy/")
        self.assertEqual((get_status, head_status), (200, 200))
        self.assertEqual(head_body, b"")
        self.assertEqual(int(head_headers["Content-Length"]), len(body))
        self.assertIn(b"legacy-theme.css", body)
        self.assertEqual(self.request("GET", "/legacy")[0], 308)

    def test_static_scope_excludes_runtime_sources(self):
        for path in (
            "/.runtime/toolchain/installed.json",
            "/thermal/server.py",
            "/legacy/../serve.py",
            "/fonts/manifest.json",
        ):
            self.assertEqual(self.request("GET", path)[0], 404)

    def test_source_download_is_exact_accepted_bytes(self):
        status, headers, body = self.request("GET", "/source/weather.epw")
        self.assertEqual(status, 200)
        self.assertEqual(body, (ROOT / "sources/weather/Calgary.epw").read_bytes())
        self.assertIn("attachment", headers["Content-Disposition"])


if __name__ == "__main__":
    unittest.main()
