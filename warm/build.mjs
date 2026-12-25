// Pack the page into one file that opens anywhere: node warm/build.mjs
import { readFileSync, writeFileSync } from 'node:fs';
import { between, pump } from './heat.js';
import { score } from './lab.js';

const at = (name) => new URL(name, import.meta.url);
const text = (name) => readFileSync(at(name), 'utf8').replaceAll('\r\n', '\n');
const base64 = (name) => readFileSync(at(name)).toString('base64');

const { fields, rows } = JSON.parse(text('tests.json'));
const tests = rows.map((r) => Object.fromEntries(fields.map((f, i) => [f, r[i]])));
const close = tests.filter((t) => Math.abs(score(t) / t.scop - 1) <= 0.02).length / tests.length;
const pumps = {}, lab = {};
for (const water of [4, 5]) {
  // Tested right down into the cold, at a size a house would use, with a second full-power test above the last one.
  const fit = tests.filter((t) => t.water === water && t.tol <= -20 && t.rated >= 4 && t.rated <= 18 && t.ct > 1 && t.biv > t.tol);
  pumps[water] = fit.map((t) => [t.tol, t.biv, t.ct, t.cb, t['c-7'], t.c2, t.c7, t.c12, +(t.pt / t.rated).toFixed(3), +(t.pb / t.rated).toFixed(3)]);
  const curves = fit.map((t) => pump({ tol: t.tol, biv: t.biv, good: [t.ct, t.cb, t['c-7'], t.c2, t.c7, t.c12], most: [t.pt, t.pb] }).good);
  lab[water] = Array.from({ length: 35 }, (_, i) => {
    const t = i - 22, all = curves.map((c) => between(c, t)).sort((a, b) => a - b), pick = (q) => +all[Math.round(q * (all.length - 1))].toFixed(2);
    return { t, low: pick(0.05), mid: pick(0.5), high: pick(0.95) };
  });
}

let page = text('page/source.html');
for (const [key, value] of Object.entries({
  '@@ICING@@': base64('page/Icing.woff2'),
  '@@TEXT@@': base64('page/Round500.woff2'),
  '@@BOLD@@': base64('page/Round800.woff2'),
  '@@DATA@@': JSON.stringify({ weather: JSON.parse(text('weather.json')), count: tests.length, close, pumps, lab }),
  '@@CODE@@': (text('heat.js') + text('page/page.js')).replace(/^export /gm, ''),
}))
  page = page.replace(key, () => value);
writeFileSync(at('index.html'), page);
