import test from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { GAS, TANK, between, bill, burned, cop, evenPrice, hour, leak, most, need, pump, sized, switchover, year } from './heat.js';
import { COLD_YEAR, score } from './lab.js';

const read = (name) => JSON.parse(readFileSync(new URL(name, import.meta.url), 'utf8'));
const { fields, rows } = read('tests.json'), sheets = rows.map((r) => Object.fromEntries(fields.map((f, i) => [f, r[i]])));
const weather = Object.fromEntries(Object.entries(read('weather.json')).map(([k, v]) => [k, Float32Array.from(Buffer.from(v, 'base64'), (b) => b / 2 - 60)]));
const plain = { tol: -20, biv: -10, good: [1.5, 2, 2.5, 3.5, 4.5, 5], most: [6, 8] };
const near = (a, b, by = 1e-9) => assert.ok(Math.abs(a - b) <= by, `${a} ${b}`);

test('straight lines between the lab’s points', () => {
  const line = [[-10, 2], [0, 3], [10, 5]];
  assert.deepEqual([-20, -10, -5, 0, 5, 10, 15].map((t) => between(line, t)), [2, 2, 2.5, 3, 4, 5, 6]);
  const p = pump(plain);
  assert.equal(cop(p, -20), 1.5);
  assert.equal(cop(p, -21), 0);
  near(cop(p, -7), 2.5);
  assert.equal(most(p, -15), 7);
  assert.equal(most(p, 5), 8);
});

test('every hour, what comes in is what leaks out', () => {
  const p = pump(plain), leaky = 0.25, size = sized(p, leaky, -10);
  near(most(p, -10) * size, need(leaky, -10));
  for (const help of ['heater', 'furnace']) for (let t = -40; t <= 25; t += 0.5) {
    const h = hour(t, { p, size, leaky, help });
    near(h.air + h.power + h.heater + h.furnace, Math.max(0, 16 - t) * leaky);
    assert.ok(h.air >= 0 && h.heater >= 0 && h.furnace >= 0);
    if (t < -20) assert.equal(h.given, 0);
    if (t >= -10) assert.equal(h.heater + h.furnace, 0);
  }
});

test('the house loses what the gas bill says it does', () => {
  for (const hours of Object.values(weather)) {
    assert.equal(hours.length, 8760);
    const leaky = leak(120, hours, 0.95), sum = year(hours, { p: pump(plain), size: 1, leaky, help: 'furnace', below: 99 });
    near(bill(sum, { electricity: 12, gas: 5, furnace: 0.95, grid: 335 }).gj, 120 - TANK, 1e-6);
    near(sum.wanted, (120 - TANK) * GAS * 0.95, 1e-6);
    near(burned(leaky, hours, 0.95), 120 - TANK, 1e-6);
  }
});

test('a pump that brought one unit for one would cost the same as a heater', () => {
  const p = pump({ ...plain, good: [1, 1, 1, 1, 1, 1] }), hours = weather.Calgary, leaky = 0.2;
  const sum = year(hours, { p, size: 1, leaky, help: 'heater' });
  near(sum.power + sum.heater, sum.wanted, 1e-6);
});

test('no other switching temperature is cheaper, and the even price is even', () => {
  const p = pump(plain), hours = weather.Calgary, leaky = leak(120, hours, 0.95), set = { p, leaky, size: sized(p, leaky, -10), help: 'heater' };
  const prices = { electricity: 9, gas: 7, furnace: 0.95, grid: 335 }, best = switchover(hours, set, prices);
  assert.ok(best.below > -20 && best.below < 16);
  for (let below = -30; below <= 16; below += 0.5) assert.ok(bill(year(hours, { ...set, help: 'furnace', below }), prices).dollars >= best.dollars - 0.3);
  const sum = year(hours, set), old = bill(year(hours, { ...set, help: 'furnace', below: 99 }), prices), gas = evenPrice(sum, old, prices);
  near(bill(sum, { ...prices, gas }).dollars, old.gj * gas, 1e-6);
});

test('the lab’s own yearly scores come back out of its points', () => {
  assert.equal(COLD_YEAR.reduce((a, b) => a + b), 6446);
  const off = sheets.map((s) => Math.abs(score(s) / s.scop - 1)).sort((a, b) => a - b);
  assert.ok(sheets.length > 6000);
  assert.ok(off[Math.floor(off.length / 2)] < 0.01);
  assert.ok(off[Math.floor(off.length * 0.85)] < 0.02);
});

test('the committed page is current', () => {
  const at = new URL('index.html', import.meta.url), before = readFileSync(at, 'utf8');
  execFileSync(process.execPath, [fileURLToPath(new URL('build.mjs', import.meta.url))]);
  assert.equal(readFileSync(at, 'utf8'), before);
});
