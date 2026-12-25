const $ = (id) => document.getElementById(id);
const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
const FURNACE = 0.95, PLUM = '#7a3fb8', LEMON = '#ffc62e', RED = '#d0213a';
const degrees = (t) => `${String(Math.round(t)).replace('-', '−')}°`, many = (n) => Math.round(n).toLocaleString('en-CA'), kw = (v) => (Math.round(v * 10) / 10).toLocaleString('en-CA');
const WEATHER = Object.fromEntries(Object.entries(DATA.weather).map(([city, text]) => [city, Float32Array.from(atob(text), (c) => c.charCodeAt(0) / 2 - 60)]));
const PUMPS = Object.fromEntries(Object.entries(DATA.pumps).map(([water, rows]) => [water, rows.map(([tol, biv, ct, cb, c7m, c2, c7, c12, pt, pb]) => pump({ tol, biv, good: [ct, cb, c7m, c2, c7, c12], most: [pt, pb] }))]));
$('city').innerHTML = Object.keys(WEATHER).map((c) => `<option>${c}</option>`).join('');

let set = null, sums = null;
function read() {
  const hours = WEATHER[$('city').value], all = PUMPS[$('water').value], p = all[Math.round((+$('good').value / 100) * (all.length - 1))];
  const leaky = leak(+$('gas').value, hours, FURNACE), alone = +$('alone').value;
  set = { p, leaky, size: sized(p, leaky, alone), help: $('help').value };
  $('gaso').textContent = `${$('gas').value} GJ`;
  const q = +$('good').value;
  $('goodo').textContent = q > 90 ? 'one of the best' : q > 65 ? 'better than most' : q > 35 ? 'about average' : q > 10 ? 'worse than most' : 'one of the worst';
  $('aloneo').textContent = degrees(alone);
  $('elo').textContent = `${$('el').value}¢ a kWh`;
  $('gpo').textContent = `$${(+$('gp').value).toFixed(2)} a GJ`;
  $('grido').textContent = `${$('grid').value} g CO₂ a kWh`;
  return hours;
}

// ---- the house ----
const gum = (x, y, fill, part = 1, id = '') => `<g transform="translate(${x} ${y})">${part < 1 ? `<clipPath id="c${id}"><path d="M0 ${36 - 34 * part}h40V40H0z"/></clipPath><use href="#gum" fill="#0000001c"/>` : ''}<use href="#gum" fill="${fill}"${part < 1 ? ` clip-path="url(#c${id})"` : ''}/></g>`;
function swirl(x, y, r, spin) {
  const arm = (a) => { const p = (d, k) => { const t = ((a + d) * Math.PI) / 180; return `${(r * k * Math.cos(t)).toFixed(1)} ${(r * k * Math.sin(t)).toFixed(1)}`; }; return `<path d="M0 0Q${p(-30, 0.6)} ${p(0, 1)}A${r} ${r} 0 0 1 ${p(30, 1)}Q${p(0, 0.6)} 0 0Z" fill="${RED}"/>`; };
  return `<g transform="translate(${x} ${y})"><circle r="${r}" fill="#fff" stroke="#3d1c08" stroke-width="4"/><g>${[0, 60, 120, 180, 240, 300].map(arm).join('')}${spin && !calm ? `<animateTransform attributeName="transform" type="rotate" from="0" to="360" dur="${spin}s" repeatCount="indefinite"/>` : ''}</g></g>`;
}
function house(t) {
  const h = hour(t, set), drops = [];
  const parts = [[h.air, PLUM], [h.power, LEMON], [h.heater + h.furnace, RED]];
  let n = 0;
  for (const [amount, fill] of parts) {
    for (let left = amount; left > 0.04; left--) { drops.push([fill, Math.min(1, left), n]); n++; }
  }
  // As big as will still fit on the coldest day this house could see.
  const across = [5, 6, 8, 10, 13].find((c) => Math.ceil(need(set.leaky, -35) / c) * (316 / c) * 0.94 <= 204) ?? 16, wide = 316 / across, scale = wide / 41;
  const inside = drops.map(([fill, part, i]) => `<g transform="translate(${(134 + (i % across) * wide).toFixed(1)} ${(476 - (Math.floor(i / across) + 1) * wide * 0.86).toFixed(1)}) scale(${scale.toFixed(3)})">${gum(0, 0, fill, part, i)}</g>`).join('');
  const scallops = (x0, y0, x1, y1, count) => Array.from({ length: count }, (_, i) => { const f = (i + 0.5) / count; return `<circle cx="${(x0 + (x1 - x0) * f).toFixed(1)}" cy="${(y0 + (y1 - y0) * f).toFixed(1)}" r="17" fill="#fff"/>`; }).join('');
  const candy = ['#1f7a55', LEMON, RED, PLUM, '#f07fa0'];
  $('house').innerHTML = `
    <path d="M100 250h384v252H100z" fill="#a9602c" stroke="#7a3d17" stroke-width="7" stroke-linejoin="round"/>
    <path d="M126 276h332v204H126z" fill="#f8e2c4" stroke="#fff" stroke-width="8" stroke-linejoin="round"/>
    ${inside}
    <path d="M410 54h50v90h-50z" fill="#a9602c" stroke="#7a3d17" stroke-width="7"/><path d="M400 48q8-16 34-14t36 12-6 18-22 2-20 6-16-6-12-18Z" fill="#fff"/>
    <path d="M292 58L540 262H44Z" fill="#7a3d17" stroke="#7a3d17" stroke-width="26" stroke-linejoin="round"/>
    ${scallops(292, 58, 44, 262, 12)}${scallops(292, 58, 540, 262, 12)}${scallops(44, 264, 540, 264, 17)}
    ${[[292, 116], [242, 160], [292, 172], [342, 160], [190, 206], [242, 216], [342, 216], [394, 206]].map(([x, y], i) => `<circle cx="${x}" cy="${y}" r="15" fill="${candy[i % 5]}"/><circle cx="${x - 5}" cy="${y - 5}" r="4" fill="#fff" opacity=".7"/>`).join('')}
    <path d="M500 380h120v112H500z" fill="#a9602c" stroke="#fff" stroke-width="8" stroke-linejoin="round"/>
    ${swirl(560, 436, 42, h.given ? 5 - Math.min(4.2, (h.given / (set.size * most(set.p, t) || 1)) * 4) : 0)}
    <path d="M484 440h16" stroke="#3d1c08" stroke-width="9"/>`;
  $('house').setAttribute('aria-label', `A gingerbread house needing ${kw(h.wanted)} kilowatts: ${kw(h.air)} from the air outside, ${kw(h.power)} from electricity for the pump, ${kw(h.heater + h.furnace)} from ${set.help === 'heater' ? 'an electric heater' : 'the gas furnace'}.`);
  $('now').textContent = `${degrees(t)} outside`;
  const units = cop(set.p, t);
  $('tells').innerHTML = !h.wanted ? 'Warm enough. Nothing’s running.' : t < set.p.stops ? `Below ${degrees(set.p.stops)}, the coldest it was tested. It’s off, and the ${set.help} does everything.` : !h.given ? 'It can’t keep up, so the furnace takes over.' :
    `Every unit of electricity brings <b>${units.toFixed(1)}</b> of heat.${h.heater ? ' It’s flat out, and still needs help.' : ''}`;
  $('kair').textContent = `${kw(h.air)} kW from the cold air`;
  $('kpower').textContent = `${kw(h.power)} kW of electricity`;
  $('khelp').textContent = `${kw(h.heater + h.furnace)} kW from the ${set.help}`;
  sky(t);
}

const mix = (a, b, f) => a.map((v, i) => Math.round(v + (b[i] - v) * f));
function sky(t) {
  const stops = [[-35, [86, 92, 176]], [-15, [122, 160, 226]], [0, [160, 206, 238]], [10, [190, 230, 226]], [18, [255, 214, 158]]];
  let i = 1;
  while (i < stops.length - 1 && t > stops[i][0]) i++;
  const [[a, from], [b, to]] = [stops[i - 1], stops[i]];
  $('sky').style.background = `rgb(${mix(from, to, Math.max(0, Math.min(1, (t - a) / (b - a)))).join(' ')})`;
  $('snow').hidden = t > 0;
  const y = 418 - ((t + 35) / 53) * 370;
  $('canepic').innerHTML = `<defs><pattern id="stripe" width="40" height="40" patternUnits="userSpaceOnUse" patternTransform="rotate(-35)"><path d="M0 0h40v20H0z" fill="${RED}"/><path d="M0 20h40v20H0z" fill="#fff"/></pattern><clipPath id="level"><path d="M0 ${y}h150V470H0z"/></clipPath></defs>
    <path class="tube" d="M64 30a22 22 0 0 1 44 0V410a22 22 0 0 1-44 0Z" fill="#ffffff80" stroke="#fff" stroke-width="7"/>
    <path d="M64 30a22 22 0 0 1 44 0V410a22 22 0 0 1-44 0Z" fill="url(#stripe)" clip-path="url(#level)"/>
    ${[-30, -20, -10, 0, 10].map((v) => `<path d="M50 ${418 - ((v + 35) / 53) * 370}h-10" stroke="#3d1c08" stroke-width="4"/><text x="34" y="${424 - ((v + 35) / 53) * 370}" text-anchor="end" style="font:800 17px Round;fill:#3d1c08">${degrees(v)}</text>`).join('')}
    <circle cx="86" cy="${y}" r="25" fill="${LEMON}" stroke="#3d1c08" stroke-width="5"/><path d="M78 ${y - 5}l8-8 8 8M78 ${y + 5}l8 8 8-8" fill="none" stroke="#3d1c08" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>`;
}
$('snow').innerHTML = Array.from({ length: 26 }, (_, i) => `<i class="flake" style="left:${(i * 37) % 100}%;animation-duration:${7 + ((i * 13) % 9)}s;animation-delay:-${(i * 17) % 14}s"></i>`).join('');

// ---- the year ----
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'], LONG = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
function calendar(hours) {
  const out = [];
  let day = 0, helped = 0;
  LONG.forEach((length, m) => {
    out.push(`<text x="44" y="${28 + m * 38}" text-anchor="end">${MONTHS[m]}</text>`);
    for (let d = 0; d < length; d++, day++) {
      const s = year(hours.subarray(day * 24, day * 24 + 24), set), help = s.heater + s.furnace, any = help > 0.05 * s.wanted;
      if (any) helped++;
      const x = 58 + d * 24.6, y = 8 + m * 38;
      if (s.wanted < 0.02 * 24) out.push(`<circle cx="${x + 11}" cy="${y + 14}" r="4" fill="#fff" opacity=".5"/>`);
      else out.push(`<g transform="translate(${x} ${y}) scale(.58 .78)"><title>${d + 1} ${MONTHS[m]}: ${kw(s.wanted / 24)} kW on average</title><use href="#gum" fill="${any ? RED : PLUM}"/></g>`);
    }
  });
  $('days').innerHTML = out.join('');
  sums = year(hours, set);
  const share = sums.wanted ? sums.given / sums.wanted : 1;
  $('days').setAttribute('aria-label', `${365 - helped} days on its own, ${helped} with help`);
  $('yearsaid').innerHTML = `Purple days it managed alone. Red days it needed the ${set.help}: <b>${helped}</b> of them. Over the year the pump gave <b>${Math.round(share * 100)}%</b> of the heat, and got <b>${sums.power ? (sums.given / sums.power).toFixed(1) : '0'}</b> units of heat out of each unit of electricity.`;
}

// ---- the money ----
function costs(hours) {
  const prices = { electricity: +$('el').value, gas: +$('gp').value, furnace: FURNACE, grid: +$('grid').value };
  const old = bill({ ...year(hours, { ...set, help: 'furnace', below: 99 }) }, prices);
  const heater = year(hours, { ...set, help: 'heater' }), alone = bill(heater, prices), both = switchover(hours, set, prices);
  const ways = [['Gas furnace', old, ''], ['Pump, with an electric heater', alone, ''], ['Pump and furnace, whichever’s cheaper', both, both.below >= ROOM ? 'That’s gas every time, at these prices.' : `Switch to gas below ${degrees(both.below)}.`]];
  const least = Math.min(...ways.map((w) => w[1].co2));
  $('ways').innerHTML = ways.map(([name, b, note]) => `<div class="way${b.co2 === least ? ' best' : ''}"><h3>${name}</h3><div class="cash">$${many(b.dollars)}</div><p>a year. ${note}</p><p><b>${(b.co2 / 1000).toFixed(1)} tonnes</b> of CO₂${b.co2 === least ? ', the least' : ''}</p></div>`).join('');
  const even = evenPrice(heater, old, prices);
  $('costsaid').innerHTML = `${alone.dollars > old.dollars ? `The pump costs <b>$${many(alone.dollars - old.dollars)}</b> more to run than gas here` : `The pump saves <b>$${many(old.dollars - alone.dollars)}</b> a year here`}${alone.co2 < old.co2 ? `, and makes <b>${Math.round((1 - alone.co2 / old.co2) * 100)}%</b> less CO₂` : ', and makes more CO₂ too, because of how this electricity is made'}. They’d cost the same with gas at <b>$${even.toFixed(2)}</b> a gigajoule.`;
}

// ---- the lab ----
function lab() {
  const L = DATA.lab[$('water').value], x = (t) => 50 + ((t + 22) / 34) * 680, y = (v) => 390 - (v / 9) * 360;
  const area = (a, b) => `M${L.map((r) => `${x(r.t).toFixed(1)} ${y(r[a]).toFixed(1)}`).join('L')}L${L.toReversed().map((r) => `${x(r.t).toFixed(1)} ${y(r[b]).toFixed(1)}`).join('L')}Z`;
  const line = (f) => `M${L.map((r) => `${x(r.t).toFixed(1)} ${y(f(r)).toFixed(1)}`).join('L')}`;
  $('lab').innerHTML = [0, 2, 4, 6, 8].map((v) => `<path d="M50 ${y(v)}H730" stroke="#fff" stroke-opacity=".3" stroke-width="2"/><text x="38" y="${y(v) + 6}" text-anchor="end">${v}</text>`).join('') +
    [-20, -10, 0, 10].map((t) => `<text x="${x(t)}" y="418" text-anchor="middle">${degrees(t)}</text>`).join('') +
    `<path d="${area('low', 'high')}" fill="#fff" opacity=".28"/><path d="${line((r) => r.mid)}" fill="none" stroke="#fff" stroke-width="5"/><path d="${line((r) => cop(set.p, Math.max(r.t, set.p.stops)))}" fill="none" stroke="${LEMON}" stroke-width="6"/><path d="M50 ${y(1)}H730" stroke="${RED}" stroke-width="5" stroke-dasharray="4 11" stroke-linecap="round"/>
    <text x="726" y="${y(1) + 24}" text-anchor="end">An electric heater</text>`;
  const cold = L[0], warm = L.find((r) => r.t === 7);
  $('labh').textContent = `${many(DATA.count)} lab tests`;
  $('lab').setAttribute('aria-label', `Units of heat for each unit of electricity, by temperature outside. The middle pump gets ${cold.mid.toFixed(1)} at minus 22 and ${warm.mid.toFixed(1)} at 7 degrees.`);
  $('labsaid').innerHTML = `Units of heat for each unit of electricity. The white line is the middle pump, the pale band is most of them, and yellow is yours. Even at −22° the middle one gives <b>${cold.mid.toFixed(1)}</b>, against 1 for a plain electric heater. At 7° it’s <b>${warm.mid.toFixed(1)}</b>. Each sheet also has the lab’s own score for a whole year. Working that score out from the points on this chart comes within 2% for ${Math.round(DATA.close * 100)} in 100 of them.`;
}

let temp = 8, touched = false;
function all() { const hours = read(); house(temp); calendar(hours); costs(hours); lab(); }
// Moving somewhere else takes the same house along, so the gas it burns changes with the weather.
$('city').addEventListener('input', () => { $('gas').value = 5 * Math.round((TANK + burned(set.leaky, WEATHER[$('city').value], FURNACE)) / 5); all(); });
for (const id of ['gas', 'water', 'good', 'alone', 'help']) $(id).addEventListener('input', all);
for (const id of ['el', 'gp', 'grid']) $(id).addEventListener('input', () => costs(read()));
$('temp').addEventListener('input', () => { touched = true; temp = +$('temp').value; house(temp); });
all();
// Show what the candy cane does, until somebody takes hold of it.
if (!calm) {
  const start = performance.now();
  (function slide(now) {
    if (touched) return;
    const f = Math.min(1, Math.max(0, (now - start - 900) / 6500));
    const next = Math.round(8 - 27 * (f < 0.5 ? 2 * f * f : 1 - (2 - 2 * f) ** 2 / 2));
    if (next !== temp) { temp = next; $('temp').value = temp; house(temp); }
    if (f < 1) requestAnimationFrame(slide);
  })(start);
} else { temp = -19; $('temp').value = temp; house(temp); }
