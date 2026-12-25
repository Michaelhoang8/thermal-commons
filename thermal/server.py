"""Loopback-only, bounded HTTP surface for retained runs and native jobs."""

import csv
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import mimetypes
from pathlib import Path
import re
import socket
import threading
import time
from urllib.parse import parse_qs, urlsplit
import zipfile

from .contracts import ROOT, SCENARIOS, canonical, decode, sha, source_snapshot
from .report import weather


APP_RULES = "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; font-src 'self'; worker-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
# The heat pump page is one closed file: everything it needs is inside it, and it can't fetch anything.
PAGE_RULES = "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; font-src data:; base-uri 'none'; frame-ancestors 'none'"


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address, service):
        self.service = service
        self.slots = threading.BoundedSemaphore(8)
        self.sources, self.blobs = source_snapshot()
        self.weather = weather()
        super().__init__(address, Handler)

    def process_request(self, request, client_address):
        if not self.slots.acquire(blocking=False):
            request.close()
            return
        try:
            super().process_request(request, client_address)
        except Exception:
            self.slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.slots.release()


class Handler(BaseHTTPRequestHandler):
    server: Server

    def setup(self):
        super().setup()
        self.connection.settimeout(5)

    def send(
        self,
        status,
        body,
        content_type="application/json; charset=utf-8",
        filename=None,
        rules=APP_RULES,
    ):
        if not isinstance(body, bytes):
            body = canonical(body)
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            rules,
        )
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def allowed(self, mutation=False):
        hosts = self.headers.get_all("Host", [])
        expected = {
            f"127.0.0.1:{self.server.server_port}",
            f"localhost:{self.server.server_port}",
        }
        if len(hosts) != 1 or hosts[0] not in expected:
            raise ValueError("Use the exact loopback Host and port")
        origins = self.headers.get_all("Origin", [])
        if origins and (len(origins) != 1 or origins[0] != "http://" + hosts[0]):
            raise ValueError("Cross-origin requests are not supported")
        if mutation and self.headers.get("Sec-Fetch-Site") == "cross-site":
            raise ValueError("Cross-site mutation rejected")

    def body(self):
        lengths = self.headers.get_all("Content-Length", [])
        if (
            len(lengths) != 1
            or not re.fullmatch(r"[0-9]{1,5}", lengths[0])
            or self.headers.get("Transfer-Encoding")
        ):
            raise ValueError("One bounded Content-Length is required")
        size = int(lengths[0])
        if not 1 <= size <= 4096 or self.headers.get_content_type() != "application/json":
            raise ValueError("A JSON body of at most 4096 bytes is required")
        deadline = time.monotonic() + 5
        chunks = bytearray()
        while len(chunks) < size:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("Request body deadline exceeded")
            self.connection.settimeout(remaining)
            chunk = self.rfile.read1(size - len(chunks))
            if not chunk:
                raise ValueError("Incomplete request body")
            chunks.extend(chunk)
        if time.monotonic() >= deadline:
            raise TimeoutError("Request body deadline exceeded")
        return decode(bytes(chunks))

    def do_GET(self):
        try:
            self.allowed()
            split = urlsplit(self.path)
            path = split.path
            if path == "/api/meta":
                weather_meta = {k: v for k, v in self.server.weather.items() if k != "hourly"}
                self.send(
                    200,
                    {
                        "runs": self.server.service.list(),
                        "source": self.server.sources,
                        "weather": weather_meta,
                        "presets": SCENARIOS,
                        "issues": self.server.service.issues,
                        "active_job": self.server.service.current_job(),
                        "native_available": (ROOT / ".runtime/toolchain/installed.json").exists(),
                    },
                )
            elif path == "/api/weather":
                self.send(200, self.server.weather)
            elif match := re.fullmatch(r"/api/jobs/([a-f0-9]{32})", path):
                self.send(200, self.server.service.get_job(match[1]))
            elif match := re.fullmatch(
                r"/api/runs/([a-f0-9]{64})(?:/(hourly.csv|archive.zip))?", path
            ):
                run_id, kind = match.groups()
                report = self.server.service.report(run_id)
                if kind == "hourly.csv":
                    stream = io.StringIO(newline="")
                    writer = csv.writer(stream, lineterminator="\n")
                    names = list(report["series"])
                    writer.writerow(
                        [
                            "model_hour_ending",
                            *[f"{n} [{report['series'][n]['unit']}]" for n in names],
                        ]
                    )
                    for i, label in enumerate(report["hour_labels"]):
                        writer.writerow([label, *[report["series"][n]["values"][i] for n in names]])
                    self.send(
                        200,
                        stream.getvalue().encode(),
                        "text/csv; charset=utf-8",
                        "thermal-hourly.csv",
                    )
                elif kind == "archive.zip":
                    directory = self.server.service.artifact_path(run_id)
                    manifest = decode((directory / "manifest.json").read_bytes())
                    if manifest["run_id"] != run_id:
                        raise ValueError("Accepted archive identity changed during download")
                    out = io.BytesIO()
                    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_STORED) as archive:
                        archive.writestr("manifest.json", canonical(manifest) + b"\n")
                        for name, expected in manifest["files"].items():
                            raw = (directory / name).read_bytes()
                            if len(raw) != expected["bytes"] or sha(raw) != expected["sha256"]:
                                raise ValueError("Accepted archive changed during download")
                            archive.writestr(name, raw)
                    self.send(
                        200,
                        out.getvalue(),
                        "application/zip",
                        "thermal-native-evidence.zip",
                    )
                else:
                    self.send(
                        200,
                        report,
                        filename="thermal-scenario.json"
                        if parse_qs(split.query).get("download") == ["1"]
                        else None,
                    )
            elif path in (
                "/source/model.idf",
                "/source/weather.epw",
                "/source/design.ddy",
            ):
                key = {
                    "/source/model.idf": "model/SmallOffice.idf",
                    "/source/weather.epw": "weather/Calgary.epw",
                    "/source/design.ddy": "weather/Calgary.ddy",
                }[path]
                self.send(
                    200,
                    self.server.blobs[key],
                    "application/octet-stream",
                    Path(key).name,
                )
            elif path == "/warm":
                self.send(
                    200,
                    (ROOT / "warm/index.html").read_bytes(),
                    "text/html; charset=utf-8",
                    rules=PAGE_RULES,
                )
            elif path == "/legacy":
                self.send_response(308)
                self.send_header("Location", "/legacy/")
                self.send_header("Content-Length", "0")
                self.end_headers()
            elif path.startswith("/legacy/"):
                name = path.removeprefix("/legacy/") or "index.html"
                if name not in {
                    "index.html",
                    "app.js",
                    "core.js",
                    "worker.js",
                    "style.css",
                }:
                    raise KeyError("Unknown legacy asset")
                raw = (ROOT / name).read_bytes()
                content_type = (
                    "text/javascript"
                    if name.endswith(".js")
                    else "text/css"
                    if name.endswith(".css")
                    else "text/html"
                )
                self.send(200, raw, content_type + "; charset=utf-8")
            else:
                name = "index.html" if path == "/" else path.lstrip("/")
                file = (ROOT / "web" / name).resolve()
                if (
                    not file.is_relative_to((ROOT / "web").resolve())
                    or not file.is_file()
                    or file.suffix not in (".html", ".css", ".js", ".woff2")
                ):
                    raise KeyError("Unknown asset")
                content_type = (
                    "text/javascript"
                    if file.suffix == ".js"
                    else "font/woff2"
                    if file.suffix == ".woff2"
                    else mimetypes.guess_type(file.name)[0] or "application/octet-stream"
                )
                if file.suffix in (".html", ".css", ".js"):
                    content_type += "; charset=utf-8"
                self.send(200, file.read_bytes(), content_type)
        except KeyError as error:
            self.send(404, {"error": str(error)})
        except (ValueError, OSError, TypeError) as error:
            self.send(400, {"error": str(error)})

    do_HEAD = do_GET

    def do_POST(self):
        try:
            self.allowed(mutation=True)
            value = self.body()
            path = urlsplit(self.path).path
            if path == "/api/jobs":
                self.send(202, self.server.service.submit(value))
            elif match := re.fullmatch(r"/api/jobs/([a-f0-9]{32})/cancel", path):
                if value != {}:
                    raise ValueError("Cancellation body must be an empty object")
                self.send(200, self.server.service.cancel(match[1]))
            else:
                raise KeyError("Unknown operation")
        except (TimeoutError, socket.timeout) as error:
            self.send(408, {"error": str(error)})
        except KeyError as error:
            self.send(404, {"error": str(error)})
        except (ValueError, OSError, TypeError, RecursionError) as error:
            self.send(400, {"error": str(error)})
        except RuntimeError as error:
            self.send(409, {"error": str(error)})

    def log_message(self, format, *args):
        pass
