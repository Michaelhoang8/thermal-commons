const $ = (id) => document.getElementById(id);
const number = (value, digits = 1) =>
  value.toLocaleString('en-CA', { maximumFractionDigits: digits, minimumFractionDigits: digits });
const months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const days = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
let meta,
  report,
  baseline,
  weather,
  selected = 0,
  epoch = 0,
  job = null,
  closing = false;
const cache = new Map();

async function api(url, body) {
  const response = await fetch(
    url,
    body === undefined
      ? {}
      : {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(body),
        },
  );
  const value = await response.json();
  if (!response.ok) throw new Error(value.error || `Request failed (${response.status})`);
  return value;
}
function notice(message, error = false) {
  $('notice').textContent = message;
  $('notice').classList.toggle('error', error);
}
function el(tag, text, className) {
  const node = document.createElement(tag);
  node.textContent = text;
  if (className) node.className = className;
  return node;
}
function pair(parent, label, value) {
  parent.append(el('dt', label), el('dd', value));
}
function title(parameters) {
  const known = Object.entries(meta.presets).find(
    ([, p]) => p.lighting === parameters.lighting && p.infiltration === parameters.infiltration,
  );
  return known
    ? {
        baseline: 'Baseline',
        lighting: 'Lighting −25%',
        envelope: 'Infiltration −40%',
        combined: 'Lighting + infiltration',
      }[known[0]]
    : `Lighting ${number(parameters.lighting, 2)} · infiltration ${number(parameters.infiltration, 2)}`;
}
function compatible(left, right) {
  return ['implementation', 'source_files', 'conversion_sha256', 'tool'].every(
    (key) => JSON.stringify(left.identity[key]) === JSON.stringify(right.identity[key]),
  );
}
async function fetchReport(id) {
  if (!cache.has(id)) {
    const value = await api(`/api/runs/${id}`);
    cache.set(id, value);
  }
  return cache.get(id);
}
async function selectRun(id) {
  const ticket = ++epoch;
  $('run').disabled = true;
  try {
    const next = await fetchReport(id);
    if (ticket !== epoch) return;
    report = next;
    $('run').value = id;
    $('difference').disabled = !baseline || !compatible(report, baseline);
    if ($('difference').disabled) $('difference').checked = false;
    $('electric-total').textContent = number(report.totals_kwh['Electricity:Facility']);
    $('gas-total').textContent = number(report.totals_kwh['NaturalGas:Facility']);
    $('warnings').textContent = `${report.diagnostics.warning_count} warnings · 0 severe`;
    $('area').textContent = number(
      report.zones.filter((z) => z.name !== 'ATTIC').reduce((a, b) => a + b.area_m2, 0),
      2,
    );
    $('run-hash').textContent = `Run ${id.slice(0, 12)}`;
    $('download-json').href = `/api/runs/${id}?download=1`;
    $('download-csv').href = `/api/runs/${id}/hourly.csv`;
    $('download-native').href = `/api/runs/${id}/archive.zip`;
    notice(
      `${title(report.parameters)} · native EnergyPlus 26.2 · accepted with ${report.diagnostics.warning_count} disclosed model warnings`,
    );
    draw();
    details();
    renderPanel();
  } catch (error) {
    if (ticket !== epoch) return;
    if (report) $('run').value = report.run_id;
    notice(error.message, true);
  } finally {
    if (ticket === epoch) $('run').disabled = false;
  }
}
function metricValues() {
  const key = $('metric').value;
  const data = report.series[key];
  const divisor = data.unit === 'J' ? 3_600_000 : 1;
  const difference = $('difference').checked && baseline && compatible(report, baseline);
  const values = data.values.map(
    (v, i) => (v - (difference ? baseline.series[key].values[i] : 0)) / divisor,
  );
  return { values, difference, unit: data.unit === 'J' ? 'kWh' : '°C' };
}
function color(value, min, max, difference) {
  const stops = difference
    ? [
        [93, 161, 170],
        [35, 39, 42],
        [234, 141, 100],
      ]
    : [
        [26, 43, 47],
        [62, 122, 122],
        [220, 182, 113],
        [222, 112, 78],
      ];
  const t =
    max === min ? 0 : Math.max(0, Math.min(1, (value - min) / (max - min))) * (stops.length - 1);
  const index = Math.min(stops.length - 2, Math.floor(t));
  return `rgb(${stops[index].map((v, i) => Math.round(v + (stops[index + 1][i] - v) * (t - index))).join(',')})`;
}
function draw() {
  if (!report) return;
  const canvas = $('calendar'),
    rect = canvas.getBoundingClientRect(),
    dpr = window.devicePixelRatio || 1;
  canvas.width = Math.round(rect.width * dpr);
  canvas.height = Math.round(rect.height * dpr);
  const context = canvas.getContext('2d');
  context.scale(dpr, dpr);
  const { values, difference, unit } = metricValues();
  let min = Math.min(...values),
    max = Math.max(...values);
  if (difference) {
    max = Math.max(Math.abs(min), Math.abs(max));
    min = -max;
  }
  $('scale-min').textContent = number(min, 1);
  $('scale-max').textContent = number(max, 1);
  $('unit').textContent = unit;
  $('gradient').style.background = difference
    ? 'linear-gradient(90deg,#5da1aa,#23272a,#ea8d64)'
    : '';
  $('comparison-note').textContent = difference
    ? `Calendar: ${title(report.parameters)} minus baseline · details are absolute`
    : 'Each field uses its own displayed scale';
  const dx = rect.width / 365,
    dy = rect.height / 24;
  for (let d = 0; d < 365; d++)
    for (let h = 0; h < 24; h++) {
      context.fillStyle = color(values[d * 24 + h], min, max, difference);
      context.fillRect(d * dx, h * dy, dx + 0.25, dy + 0.25);
    }
  context.strokeStyle = '#15171980';
  context.lineWidth = 1;
  let day = 0;
  for (const n of days) {
    day += n;
    context.beginPath();
    context.moveTo(day * dx, 0);
    context.lineTo(day * dx, rect.height);
    context.stroke();
  }
  const d = Math.floor(selected / 24),
    h = selected % 24;
  context.strokeStyle = '#fff5df';
  context.lineWidth = 1.5;
  context.strokeRect(Math.max(1, d * dx), Math.max(1, h * dy), Math.max(2, dx), dy);
  canvas.setAttribute(
    'aria-label',
    `${report.hour_labels[selected]}, ${number(values[selected], 3)} ${unit}. Use arrow keys to inspect adjacent hours.`,
  );
  drawDay();
}
function svgNode(tag, attrs) {
  const node = document.createElementNS('http://www.w3.org/2000/svg', tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
  return node;
}
function drawDay() {
  const day = Math.floor(selected / 24),
    svg = $('day-profile');
  const viewWidth = svg.getBoundingClientRect().width;
  if (viewWidth <= 0) return;
  svg.setAttribute('viewBox', `0 0 ${viewWidth} 190`);
  svg.replaceChildren();
  const gas = report.series['NaturalGas:Facility'].values
    .slice(day * 24, day * 24 + 24)
    .map((v) => v / 3_600_000);
  const electric = report.series['Electricity:Facility'].values
    .slice(day * 24, day * 24 + 24)
    .map((v) => v / 3_600_000);
  const max = Math.max(...gas, ...electric, 1),
    left = 38,
    bottom = 160,
    width = viewWidth - left - 14,
    step = width / 24,
    groupWidth = Math.min(20, step * 0.82),
    gap = Math.min(2, step * 0.15),
    barWidth = (groupWidth - gap) / 2;
  for (const fraction of [0, 0.5, 1]) {
    const y = bottom - fraction * 135;
    svg.append(
      svgNode('line', {
        x1: left,
        x2: left + width,
        y1: y,
        y2: y,
        stroke: '#414747',
        'stroke-width': '.7',
      }),
    );
    const text = svgNode('text', {
      x: 1,
      y: y + 4,
      fill: '#b6b5af',
      'font-size': 12,
      'font-family': 'Gabarito',
    });
    text.textContent = number(max * fraction, 0);
    svg.append(text);
  }
  for (let h = 0; h < 24; h++) {
    const x = left + h * step + (step - groupWidth) / 2;
    if (h === selected % 24)
      svg.append(
        svgNode('rect', { x: left + h * step, y: 8, width: step, height: 155, fill: '#ffffff08' }),
      );
    svg.append(
      svgNode('rect', {
        x,
        y: bottom - (gas[h] / max) * 135,
        width: barWidth,
        height: Math.max(0.5, (gas[h] / max) * 135),
        fill: '#eea176',
      }),
    );
    svg.append(
      svgNode('rect', {
        x: x + barWidth + gap,
        y: bottom - (electric[h] / max) * 135,
        width: barWidth,
        height: Math.max(0.5, (electric[h] / max) * 135),
        fill: '#81c7be',
      }),
    );
    if (h % 6 === 0 || h === 23) {
      const label = svgNode('text', {
        x: h === 0 ? left : h === 23 ? left + width : left + (h + 0.5) * step,
        y: 184,
        'text-anchor': h === 0 ? 'start' : h === 23 ? 'end' : 'middle',
        class: 'hour-tick',
        fill: '#b6b5af',
        'font-size': 12,
        'font-family': 'Gabarito',
      });
      label.textContent = `${String(h + 1).padStart(2, '0')}:00`;
      svg.append(label);
    }
  }
}
function details() {
  if (!report || !weather) return;
  const day = Math.floor(selected / 24),
    date = new Date(Date.UTC(2017, 0, day + 1));
  $('day').value = day;
  $('day-title').textContent = date.toLocaleDateString('en-CA', {
    month: 'long',
    day: 'numeric',
    timeZone: 'UTC',
  });
  $('hour-title').textContent = `Hour ending ${String((selected % 24) + 1).padStart(2, '0')}:00`;
  $('source-year').textContent = `Weather month: ${weather.hourly[selected].source_year}`;
  const values = $('hour-values');
  values.replaceChildren();
  pair(
    values,
    'Space heating · gas',
    `${number(report.series['Heating:NaturalGas'].values[selected] / 3_600_000, 3)} kWh`,
  );
  pair(
    values,
    'Space cooling · electricity',
    `${number(report.series['Cooling:Electricity'].values[selected] / 3_600_000, 3)} kWh`,
  );
  pair(
    values,
    'Core zone · hourly mean',
    `${number(report.series['CORE_ZN:Zone Mean Air Temperature'].values[selected], 2)} °C`,
  );
  pair(
    values,
    'Outdoor · simulated mean',
    `${number(report.series['Environment:Site Outdoor Air Drybulb Temperature'].values[selected], 2)} °C`,
  );
  pair(values, 'Outdoor · EPW endpoint', `${number(weather.hourly[selected].dry_bulb_c, 1)} °C`);
}
function chooseHour(index) {
  selected = Math.max(0, Math.min(8759, index));
  draw();
  details();
}
function openPanel(tab = 'scenario') {
  document
    .querySelectorAll('[data-tab]')
    .forEach((b) => b.setAttribute('aria-selected', String(b.dataset.tab === tab)));
  document.querySelectorAll('.panel-view').forEach((view) => {
    view.hidden = view.id !== `tab-${tab}`;
  });
  $('panel-title').textContent = {
    scenario: 'Simulation',
    building: 'Reference building',
    source: 'Source weather',
    diagnostics: 'Native diagnostics',
  }[tab];
  if (!$('panel').open) $('panel').showModal();
}
function renderPanel() {
  if (!report) return;
  const list = $('history');
  list.replaceChildren();
  for (const item of meta.runs) {
    const row = el('div', '', 'history-row'),
      label = el('div', title(item.parameters));
    label.append(el('span', `${item.run_id.slice(0, 10)} · ${item.warning_count} warnings`));
    const button = el('button', item.run_id === report.run_id ? 'Selected' : 'View');
    button.disabled = item.run_id === report.run_id;
    button.addEventListener('click', () => selectRun(item.run_id));
    row.append(label, button);
    list.append(row);
  }
  $('diagnostics').textContent = report.diagnostics.native_text;
  const checks = $('checks');
  checks.replaceChildren();
  pair(checks, 'Native process', `${number(report.measurements.elapsed_seconds, 2)} s · exit 0`);
  pair(
    checks,
    'Peak working set',
    `${number(report.measurements.peak_working_set_bytes / 1048576, 1)} MiB`,
  );
  pair(checks, 'Complete intervals', '8,760 / 8,760');
  pair(
    checks,
    'CSV vs SQLite',
    `max difference ${report.reconciliation.hourly_csv_sql_max_abs_error}`,
  );
  pair(
    checks,
    'Electric balance residual',
    `${report.reconciliation.end_use_max_abs_error_j.Electricity.toExponential(2)} J`,
  );
  pair(
    checks,
    'Gas balance residual',
    `${report.reconciliation.end_use_max_abs_error_j.NaturalGas.toExponential(2)} J`,
  );
  const zoneList = $('zone-list');
  zoneList.replaceChildren();
  for (const zone of report.zones) {
    const row = el('div');
    row.append(
      el('span', zone.name.replaceAll('_', ' ')),
      el('span', `${number(zone.area_m2, 2)} m²${zone.name === 'ATTIC' ? ' · unconditioned' : ''}`),
    );
    zoneList.append(row);
  }
  const building = $('building');
  building.replaceChildren();
  const vertices = report.floors.flatMap((f) => f.vertices),
    xs = vertices.map((v) => v[0]),
    ys = vertices.map((v) => v[1]);
  const x0 = Math.min(...xs),
    y0 = Math.min(...ys),
    scale = Math.min(380 / (Math.max(...xs) - x0), 240 / (Math.max(...ys) - y0));
  report.floors.forEach((floor, i) => {
    const points = floor.vertices.map((v) => [30 + (v[0] - x0) * scale, 270 - (v[1] - y0) * scale]);
    building.append(
      svgNode('polygon', {
        points: points.map((v) => v.join(',')).join(' '),
        fill: ['#735844', '#3a6261', '#435455', '#635e46', '#5f5151'][i],
        stroke: '#d9d5c9',
        'stroke-width': 1,
      }),
    );
    const text = svgNode('text', {
      x: points.reduce((s, p) => s + p[0], 0) / points.length,
      y: points.reduce((s, p) => s + p[1], 0) / points.length + 4,
      'text-anchor': 'middle',
      fill: '#fff6e9',
      'font-size': 12,
      'font-family': 'Gabarito',
    });
    text.textContent = floor.zone.replace('Perimeter_ZN_', 'P').replace('Core_ZN', 'Core');
    building.append(text);
  });
  const capacities = $('capacities');
  capacities.replaceChildren();
  for (const item of report.capacities.filter((x) => /Capacity/.test(x.description)))
    capacities.append(
      el('p', `${item.name}: ${item.description} ${number(item.value, 1)} ${item.unit}`),
    );
}
async function refreshRuns(selectedId) {
  meta = await api('/api/meta');
  $('run').replaceChildren(
    ...meta.runs.map((item) => {
      const option = el('option', title(item.parameters));
      option.value = item.run_id;
      return option;
    }),
  );
  await selectRun(selectedId);
}
async function watchJob(id) {
  while (!closing && job === id) {
    await new Promise((resolve) => setTimeout(resolve, 350));
    const state = await api(`/api/jobs/${id}`);
    if (state.state === 'completed') {
      job = null;
      await refreshRuns(state.run_id);
      $('job-status').textContent = 'Simulation accepted. Native evidence is available.';
      break;
    }
    if (['failed', 'cancelled', 'interrupted'].includes(state.state)) {
      job = null;
      $('job-status').textContent = state.error || state.state;
      notice(state.error || state.state, state.state === 'failed');
      break;
    }
  }
  $('submit').disabled = !meta.native_available;
  $('cancel').disabled = true;
}
$('scenario-form').addEventListener('submit', async (event) => {
  event.preventDefault();
  if (job) return;
  $('submit').disabled = true;
  try {
    const value = await api('/api/jobs', {
      lighting: Number($('lighting').value),
      infiltration: Number($('infiltration').value),
    });
    if (value.state === 'cached') {
      await selectRun(value.run_id);
      $('job-status').textContent = 'Identical accepted input reused; no simulation rerun.';
      $('submit').disabled = false;
      return;
    }
    job = value.id;
    $('cancel').disabled = false;
    $('job-status').textContent =
      'EnergyPlus is running. Current accepted result remains selected.';
    await watchJob(job);
  } catch (error) {
    notice(error.message, true);
    $('job-status').textContent = error.message;
    $('submit').disabled = false;
    $('cancel').disabled = true;
    job = null;
  }
});
$('cancel').addEventListener('click', async () => {
  if (!job) return;
  $('cancel').disabled = true;
  try {
    await api(`/api/jobs/${job}/cancel`, {});
    $('job-status').textContent = 'Cancelling native simulation…';
  } catch (error) {
    notice(error.message, true);
  }
});
document.querySelectorAll('[data-preset]').forEach((button) =>
  button.addEventListener('click', () => {
    const value = meta.presets[button.dataset.preset];
    $('lighting').value = value.lighting;
    $('infiltration').value = value.infiltration;
  }),
);
document
  .querySelectorAll('[data-tab]')
  .forEach((button) => button.addEventListener('click', () => openPanel(button.dataset.tab)));
$('close-panel').addEventListener('click', () => $('panel').close());
$('open-panel').addEventListener('click', () => openPanel());
$('open-building').addEventListener('click', () => openPanel('building'));
$('show-weather').addEventListener('click', () => openPanel('source'));
$('warnings').addEventListener('click', () => openPanel('diagnostics'));
$('run').addEventListener('change', () => selectRun($('run').value));
$('metric').addEventListener('change', draw);
$('difference').addEventListener('change', draw);
$('day').addEventListener('input', () => chooseHour(Number($('day').value) * 24 + (selected % 24)));
$('calendar').addEventListener('pointerdown', (event) => {
  if (!report) return;
  const rect = event.currentTarget.getBoundingClientRect();
  chooseHour(
    Math.min(364, Math.floor(((event.clientX - rect.left) / rect.width) * 365)) * 24 +
      Math.min(23, Math.floor(((event.clientY - rect.top) / rect.height) * 24)),
  );
});
$('calendar').addEventListener('keydown', (event) => {
  if (!report) return;
  const offset = { ArrowLeft: -24, ArrowRight: 24, ArrowUp: -1, ArrowDown: 1 }[event.key];
  if (offset) {
    event.preventDefault();
    chooseHour(selected + offset);
  }
});
new ResizeObserver(draw).observe($('calendar'));
new ResizeObserver(() => {
  if (report) drawDay();
}).observe($('day-profile'));
window.addEventListener('pagehide', () => {
  closing = true;
});
async function start() {
  try {
    [meta, weather] = await Promise.all([api('/api/meta'), api('/api/weather')]);
    for (let m = 0; m < 12; m++) {
      const span = el('span', months[m]);
      span.style.width = `${(days[m] / 365) * 100}%`;
      $('months').append(span);
    }
    const base = meta.runs.find(
      (r) => r.parameters.lighting === 1 && r.parameters.infiltration === 1,
    );
    if (!base) throw new Error('No accepted baseline. Run python scripts/build_examples.py.');
    baseline = await fetchReport(base.run_id);
    $('run').replaceChildren(
      ...meta.runs.map((r) => {
        const option = el('option', title(r.parameters));
        option.value = r.run_id;
        return option;
      }),
    );
    $('open-panel').disabled = false;
    $('metric').disabled = false;
    $('submit').disabled = !meta.native_available;
    if (!meta.native_available)
      $('job-status').textContent =
        'Retained native evidence is available. Install the pinned runtime to execute a new scenario.';
    const source = $('weather-source');
    pair(source, 'Station', `${weather.station} · ${weather.station_id}`);
    pair(source, 'Location', `${weather.latitude}°, ${weather.longitude}°`);
    pair(source, 'Elevation', `${weather.elevation_m} m`);
    pair(source, 'Calendar', '365 days · standard UTC−07');
    pair(source, 'Selected source months', weather.selected_months);
    $('source-hash').textContent = `Original EPW SHA-256\n${weather.source_sha256}`;
    await selectRun(base.run_id);
    if (meta.issues.length) notice(meta.issues.join(' · '), true);
    if (meta.active_job) {
      job = meta.active_job.id;
      $('submit').disabled = true;
      $('cancel').disabled = false;
      $('job-status').textContent =
        'Reconnected to the active simulation; accepted results remain available.';
      watchJob(job).catch((error) => notice(error.message, true));
    }
  } catch (error) {
    notice(error.message, true);
  }
}
start();
