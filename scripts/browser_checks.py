"""Hosted Chromium workflow; browser captures local review images separately."""

import json
from pathlib import Path
import socket
import subprocess
import sys
import time
from urllib.request import urlopen

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def main():
    directory = ROOT / ".runtime/browser"
    directory.mkdir(parents=True, exist_ok=True)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    log = (directory / "server.log").open("wb")
    server = subprocess.Popen(
        [sys.executable, "serve.py", "--port", str(port), "--state", str(directory / "state")],
        cwd=ROOT,
        stdout=log,
        stderr=subprocess.STDOUT,
    )
    base = f"http://127.0.0.1:{port}"
    checks = []
    try:
        deadline = time.monotonic() + 40
        while time.monotonic() < deadline:
            try:
                with urlopen(base + "/api/meta", timeout=2):
                    break
            except OSError:
                time.sleep(0.15)
        else:
            raise AssertionError("Owned browser server did not become ready")
        with sync_playwright() as p:
            browser = p.chromium.launch()
            context = browser.new_context(
                viewport={"width": 1440, "height": 1000},
                accept_downloads=True,
                record_video_dir=str(directory / "video"),
                record_video_size={"width": 1280, "height": 720},
            )
            context.tracing.start(screenshots=True, snapshots=True)
            page = context.new_page()
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            try:
                page.goto(base)
                assert page.evaluate("document.fonts.check('16px Round')")
                expect(page.locator("#electric-total")).to_have_text("63,843", timeout=40000)
                page.screenshot(path=str(directory / "calendar.png"), full_page=True)
                page.get_by_label("Showing", exact=True).select_option(label="Better lights")
                expect(page.locator("#electric-total")).to_have_text("58,995")
                page.get_by_label("Only what changed", exact=True).check()
                expect(page.locator("#comparison-note")).to_contain_text(
                    "still shows the full amounts"
                )
                page.locator("#calendar").focus()
                page.keyboard.press("ArrowRight")
                expect(page.locator("#day-title")).to_have_text("January 2")
                checks.append(
                    "native scenario, calendar-only difference and keyboard hour selection"
                )
                page.get_by_role("button", name="See the building", exact=True).click()
                expect(page.locator("#building polygon")).to_have_count(5)
                page.get_by_role("tab", name="Weather", exact=True).click()
                expect(page.locator("#weather-source")).to_contain_text("3031092")
                with page.expect_download() as download:
                    page.get_by_role("link", name="The weather file", exact=True).click()
                download.value.save_as(directory / "original.epw")
                assert (directory / "original.epw").read_bytes() == (
                    ROOT / "sources/weather/Calgary.epw"
                ).read_bytes()
                page.get_by_role("tab", name="Checks", exact=True).click()
                expect(page.locator("#diagnostics")).to_contain_text("Warning")
                page.screenshot(path=str(directory / "diagnostics.png"), full_page=True)
                page.get_by_role("tab", name="Change", exact=True).click()
                page.get_by_label("Power the lights use", exact=True).fill("0.82")
                page.get_by_label("Draughts", exact=True).fill("0.71")
                page.get_by_role("button", name="Run the year", exact=True).click()
                expect(page.locator("#job-status")).to_contain_text("Done", timeout=90000)
                run_id = page.locator("#run").input_value()
                assert len(run_id) == 64
                page.get_by_role("button", name="Close", exact=True).click()
                with page.expect_download() as download:
                    page.get_by_role("link", name="Save the numbers", exact=True).click()
                download.value.save_as(directory / "scenario.json")
                with page.expect_download() as download:
                    page.get_by_role("link", name="Save every hour", exact=True).click()
                download.value.save_as(directory / "hourly.csv")
                subprocess.run(
                    [
                        sys.executable,
                        "scripts/verify_reference.py",
                        str(directory / "state/accepted" / run_id),
                        "--report",
                        str(directory / "scenario.json"),
                        "--csv",
                        str(directory / "hourly.csv"),
                        "--output",
                        str(directory / "download-check.json"),
                    ],
                    cwd=ROOT,
                    check=True,
                    capture_output=True,
                    timeout=45,
                )
                checks.append(
                    "real native execution and independently reconciled JSON/CSV downloads"
                )
                page.get_by_role("button", name="Change something", exact=True).click()
                page.get_by_role("button", name="Run the year", exact=True).click()
                expect(page.locator("#job-status")).to_contain_text("done already")
                page.get_by_label("Power the lights use", exact=True).fill("0.83")
                page.get_by_role("button", name="Run the year", exact=True).click()
                expect(page.get_by_role("button", name="Stop", exact=True)).to_be_enabled()
                page.get_by_role("button", name="Stop", exact=True).click()
                expect(page.locator("#job-status")).to_contain_text("cancelled", timeout=20000)
                expect(page.locator("#run")).to_have_value(run_id)
                page.screenshot(path=str(directory / "cancelled.png"), full_page=True)
                checks.append("idempotent reuse and cancellation preserving accepted selection")
                page.get_by_role("button", name="Close", exact=True).click()
                page.set_viewport_size({"width": 390, "height": 844})
                page.wait_for_function("""() => {
                  const svg = document.querySelector('#day-profile');
                  return Math.abs(svg.viewBox.baseVal.width - svg.getBoundingClientRect().width) < 0.1;
                }""")
                day_geometry = page.locator("#day-profile").evaluate("""svg => {
                  const box = svg.getBoundingClientRect();
                  const matrix = svg.getScreenCTM();
                  const ticks = [...svg.querySelectorAll('.hour-tick')].map(node => {
                    const r = node.getBoundingClientRect();
                    return {left:r.left - box.left, right:r.right - box.left};
                  });
                  return {
                    width:box.width, height:box.height, ticks,
                    labelPixels:[...svg.querySelectorAll('text')].map(node =>
                      parseFloat(getComputedStyle(node).fontSize) * Math.hypot(matrix.a, matrix.b))
                  };
                }""")
                assert day_geometry["height"] >= 185
                assert min(day_geometry["labelPixels"]) >= 11.9
                assert len(day_geometry["ticks"]) == 5
                assert all(
                    0 <= tick["left"] < tick["right"] <= day_geometry["width"]
                    for tick in day_geometry["ticks"]
                )
                assert all(
                    a["right"] + 2 <= b["left"]
                    for a, b in zip(day_geometry["ticks"], day_geometry["ticks"][1:])
                )
                assert page.evaluate(
                    "document.documentElement.scrollWidth <= document.documentElement.clientWidth"
                )
                page.screenshot(path=str(directory / "mobile.png"), full_page=True)
                page.goto(base + "/legacy/")
                page.get_by_role("button", name="Race all three", exact=True).click()
                expect(page.locator("#summary tr")).to_have_count(3, timeout=20000)
                assert page.evaluate("getComputedStyle(document.body).fontFamily.includes('Round')")
                checks.append("mobile layout and real preserved Poisson worker comparison")
                checks.append(
                    "narrow day-profile: 12 px labels, fixed readable height and five bounded non-overlapping ticks"
                )
                page.goto(base + "/warm")
                page.locator("#temp").focus()
                page.keyboard.press("Home")
                expect(page.locator("#tells")).to_contain_text("It’s off")
                page.locator("#city").select_option("San Francisco")
                expect(page.locator("#yearsaid")).to_contain_text("of the heat")
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                page.screenshot(path=str(directory / "warm-phone.png"))
                checks.append("heat pump page on a phone")
                assert not errors, errors
            except Exception:
                page.screenshot(path=str(directory / "failure.png"), full_page=True)
                raise
            finally:
                context.tracing.stop(path=str(directory / "trace.zip"))
                context.close()
                browser.close()
        (directory / "checks.json").write_text(
            json.dumps(
                {
                    "passed": True,
                    "checks": checks,
                    "browser": "Chromium / Playwright 1.58.0",
                    "mobile_day_profile": day_geometry,
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
    finally:
        server.terminate()
        try:
            server.wait(timeout=20)
        except subprocess.TimeoutExpired:
            server.kill()
            server.wait(timeout=5)
        log.close()


if __name__ == "__main__":
    main()
