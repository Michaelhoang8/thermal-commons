"""Do a year again without the page's code, straight from the weather file: python warm/check_year.py

Calgary's typical year, five gas bills, both kinds of help, and 40 pumps picked at random. Every total has to match.
"""

import json
from pathlib import Path
import random
import subprocess

HERE = Path(__file__).resolve().parent
ASK = """
import { readFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
const h = await import(pathToFileURL(process.argv[1]));
const { temps, cases } = JSON.parse(readFileSync(0));
console.log(JSON.stringify(cases.map(({ gas, alone, help, test }) => {
  const [tol, biv, ct, cb, c7m, c2, c7, c12, pt, pb] = test, p = h.pump({ tol, biv, good: [ct, cb, c7m, c2, c7, c12], most: [pt, pb] });
  const leaky = h.leak(gas, temps, 0.95), set = { p, leaky, size: h.sized(p, leaky, alone), help };
  return { ...h.year(temps, set), ...h.bill(h.year(temps, set), { electricity: 12, gas: 4.5, furnace: 0.95, grid: 335 }) };
})));
"""


def line(points, t):
    points = sorted(dict(points).items())
    if t <= points[0][0]:
        return points[0][1]
    pair = next((i for i in range(1, len(points)) if t <= points[i][0]), len(points) - 1)
    (a, b), (c, d) = points[pair - 1], points[pair]
    return b + (d - b) * (t - a) / (c - a)


def by_hand(temps, gas, alone, help, test):
    tol, biv, ct, cb, c7m, c2, c7, c12, pt, pb = test
    leaky = (gas - 30) * 277.78 * 0.95 / sum(16 - t for t in temps if t < 16)
    good = [(tol, ct), (biv, cb), (-7, c7m), (2, c2), (7, c7), (12, c12)]

    def flat_out(t):
        if t >= biv or tol >= biv:
            return pb
        return pt + (pb - pt) * (t - tol) / (biv - tol)

    size = leaky * (16 - alone) / flat_out(max(alone, tol))
    kwh = burned = 0
    for t in temps:
        wanted = leaky * max(0, 16 - t)
        can = flat_out(t) * size if t >= tol else 0
        if help == "furnace" and can < wanted - 1e-9:
            burned += wanted
            continue
        given = min(wanted, can)
        if given:
            kwh += given / max(1, line(good, t))
        kwh += wanted - given
    gj = burned / 0.95 / 277.78
    return kwh, gj, kwh * 0.12 + gj * 4.5, kwh * 0.335 + gj * 50.3


def main():
    epw = (HERE.parent / "sources/weather/Calgary.epw").read_text(encoding="latin-1")
    temps = [float(row.split(",")[6]) for row in epw.splitlines()[8:]]
    rows = json.loads((HERE / "tests.json").read_text(encoding="utf-8"))["rows"]
    pick = random.Random(3)
    cases = [
        dict(gas=gas, alone=pick.randint(-18, 0), help=help, test=pick.choice(rows)[3:13])
        for gas in (60, 90, 120, 180, 240)
        for help in ("heater", "furnace")
        for _ in range(4)
    ]
    done = subprocess.run(
        ["node", "--input-type=module", "-e", ASK, str(HERE / "heat.js")],
        input=json.dumps({"temps": temps, "cases": cases}),
        capture_output=True, text=True, check=True,
    )  # fmt: skip
    worst = 0
    for case, page in zip(cases, json.loads(done.stdout)):
        for mine, theirs in zip(
            by_hand(temps, **case), (page["kwh"], page["gj"], page["dollars"], page["co2"])
        ):
            worst = max(worst, abs(mine - theirs) / max(1, abs(mine)))
    assert worst < 1e-9, worst
    print(len(cases), "years match, the furthest apart by", f"{worst:.0e}")


if __name__ == "__main__":
    main()
