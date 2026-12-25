// One house, one heat pump, 8,760 hours of weather.

export const ROOM = 16; // Below this outside, the heating comes on. People, sun and cooking do the rest.
export const GAS = 277.78; // kWh in a gigajoule
export const TANK = 30; // gigajoules a year for hot water and cooking, going by summer gas bills

/** Straight lines between measured points; flat past the cold end, carrying on past the warm end. */
export function between(points, t) {
  if (t <= points[0][0]) return points[0][1];
  for (let i = 1; i < points.length; i++) {
    const [a, b] = points[i - 1], [c, d] = points[i];
    if (t <= c) return b + ((d - b) * (t - a)) / (c - a);
  }
  const [a, b] = points.at(-2), [c, d] = points.at(-1);
  return d + ((d - b) * (t - c)) / (c - a);
}

/** Lab results for one pump, as two lines: how many units of heat a unit of electricity brings, and the most it can give. */
export function pump({ tol, biv, good, most }) {
  const tests = new Map([[tol, good[0]], [biv, good[1]], [-7, good[2]], [2, good[3]], [7, good[4]], [12, good[5]]]);
  return { stops: tol, good: [...tests].sort((a, b) => a[0] - b[0]), most: tol < biv ? [[tol, most[0]], [biv, most[1]]] : [[biv, most[1]]] };
}
export const cop = (p, t) => (t < p.stops ? 0 : Math.max(1, between(p.good, t)));
/** Above the last temperature it was tested flat out at, take it that it can do at least that much. */
export const most = (p, t) => (t < p.stops ? 0 : t >= p.most.at(-1)[0] ? p.most.at(-1)[1] : between(p.most, t));

/** How leaky the house is, in kW for every degree, from what it burned in a year with this weather. */
export function leak(gas, hours, furnace) {
  let cold = 0;
  for (const t of hours) if (t < ROOM) cold += ROOM - t;
  return (Math.max(0, gas - TANK) * GAS * furnace) / cold;
}
/** The other way round: gigajoules of gas a year to keep a house this leaky warm. */
export const burned = (leaky, hours, furnace) => hours.reduce((sum, t) => sum + Math.max(0, ROOM - t), 0) * leaky / GAS / furnace;
export const need = (leaky, t) => Math.max(0, ROOM - t) * leaky;

/** Grow or shrink the pump until it can just heat the house on its own at this temperature. */
export const sized = (p, leaky, alone) => need(leaky, alone) / most(p, Math.max(alone, p.stops));

/** One hour. Everything in kW. air is the part that comes from outside for nothing. */
export function hour(t, { p, size, leaky, help, below = -99 }) {
  const wanted = need(leaky, t), can = t < below ? 0 : most(p, t) * size;
  const given = help === 'furnace' && can < wanted - 1e-9 ? 0 : Math.min(wanted, can);
  const power = given ? given / cop(p, t) : 0, short = wanted - given;
  return { wanted, given, power, air: given - power, heater: help === 'heater' ? short : 0, furnace: help === 'furnace' ? short : 0 };
}

export function year(hours, set) {
  const sum = { wanted: 0, given: 0, power: 0, air: 0, heater: 0, furnace: 0, helped: 0, on: 0 };
  for (const t of hours) {
    const h = hour(t, set);
    for (const k of ['wanted', 'given', 'power', 'air', 'heater', 'furnace']) sum[k] += h[k];
    if (h.wanted) sum.on++;
    if (h.heater || h.furnace) sum.helped++;
  }
  return sum;
}

/** Dollars and kilograms of CO2. */
export function bill(sum, { electricity, gas, furnace, grid }) {
  const kwh = sum.power + sum.heater, gj = sum.furnace / furnace / GAS;
  return { kwh, gj, dollars: (kwh * electricity) / 100 + gj * gas, co2: (kwh * grid) / 1000 + gj * CARBON };
}
export const CARBON = 50.3; // kg of CO2 in a gigajoule of natural gas

/** With a furnace still in the house: the temperature to switch over at that makes the year cheapest. */
export function switchover(hours, set, prices) {
  let best = null;
  for (let below = -30; below <= ROOM; below++) {
    const cost = bill(year(hours, { ...set, help: 'furnace', below }), prices);
    if (!best || cost.dollars < best.dollars - 0.005) best = { below, ...cost };
  }
  return best;
}

/** The gas price at which the pump and the furnace cost the same to run. */
export function evenPrice(sum, furnaceOnly, { electricity }) {
  return (((sum.power + sum.heater) * electricity) / 100) / furnaceOnly.gj;
}
