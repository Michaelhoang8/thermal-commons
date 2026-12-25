// The lab's yearly score (SCOP, EN 14825, the colder climate), worked out again from the points on each sheet.
import { between, pump } from './heat.js';

/** Hours in the test's made-up cold year at each temperature from -22 to 15. */
export const COLD_YEAR = [1, 6, 13, 17, 19, 26, 39, 41, 35, 52, 37, 41, 43, 54, 90, 125, 169, 195, 278, 306, 454, 385, 490, 533, 380, 228, 261, 279, 229, 269, 233, 230, 243, 191, 146, 150, 97, 61];

export function score(t) {
  const p = pump({ tol: t.tol, biv: t.biv, good: [t.ct, t.cb, t['c-7'], t.c2, t.c7, t.c12], most: [t.pt, t.pb] });
  let heat = 0, power = 0;
  COLD_YEAR.forEach((hours, i) => {
    const out = i - 22, wanted = (t.rated * (16 - out)) / 38;
    const can = out < t.tol ? 0 : out < t.biv ? between(p.most, out) : wanted, given = Math.min(wanted, can);
    heat += hours * wanted;
    power += hours * ((given ? given / Math.max(0.1, between(p.good, out)) : 0) + wanted - given);
  });
  return heat / power;
}
