// One waveform plot (one or more series against time, or against frequency for an AC run) on uPlot,
// with map-like navigation and an overlay of the hover crosshair and the X / Y cursors. Series are
// scaled by unit: the first series' unit has the left value axis, the other unit (when present) the
// right one. An AC tile draws each trace as two series, magnitude on the "mag" scale and phase on the
// "phase" scale. `spec` sets the x axis (log or linear, its unit), the grid, and each value scale's
// tick labels.
//
// The plot never changes its own ranges or cursors in response to a gesture: it reports what the
// gesture asks for (onXRange / onYRange / onFit / onHover / onCursorDrag / onCursorRelease) and
// the owner applies it with setX / setY / setOverlay. That lets the workspace apply a time-axis
// or X-cursor change to every tile in an x-group through one path.
import uPlot from "./vendor/uPlot.esm.js";

const PREFIXES = [[1e12, "T"], [1e9, "G"], [1e6, "M"], [1e3, "k"], [1, ""], [1e-3, "m"], [1e-6, "µ"], [1e-9, "n"], [1e-12, "p"], [1e-15, "f"]];
const ZOOM_STEP = 1.2;
const BOX_MIN_PX = 4;
// Cursors are grabbed by their line, along its whole length, or by their label. GRAB_PX is how far
// from the line a press still grabs it, in CSS px; GRAB_PX_COARSE applies to touch pointers.
const GRAB_PX = 4;
const GRAB_PX_COARSE = 8;
const LABEL_H = 14;
const LABEL_PAD = 4;
const LABEL_GAP = 4;
const DIM_ALPHA = 0.55;
const LINE_WIDTH = 1.25;
const FOCUS_WIDTH = 2.5; // the highlighted series of a family
const MARKER_SIZE = 5; // point markers of an op sweep plot, CSS px
const FOCUS_MARKER_SIZE = 7;
const UNFOCUSED_ALPHA = 0.8; // the other series while one is highlighted: a little dimmer (the highlight is also thicker)
const CLICK_PX = 4; // a press that moves less than this is a click, not a pan

// The light theme's plot colours, for PNG export whatever theme is active. Keep in sync with the
// --plot-* tokens in app.css (custom properties of an inactive theme cannot be read).
export const LIGHT_TOKENS = {
  bg: "#ffffff", grid: "#e6e9ee", axis: "#9aa3b2", text: "#4b5563", trace: "#1d4ed8",
  cursor: "#c2410c", ycursor: "#047857", crosshair: "#6b7280",
  traces: ["#1d4ed8", "#db2777", "#ca8a04", "#7c3aed", "#111827", "#65a30d", "#a21caf", "#0891b2"],
};
// Trace i is drawn in palette colour i mod TRACE_COLOURS (--plot-trace-<n> in app.css).
export const TRACE_COLOURS = 8;

function prefixFor(magnitude) {
  if (!(magnitude > 0) || !Number.isFinite(magnitude)) return [1, ""];
  return PREFIXES.find(([scale]) => magnitude >= scale * 0.9995) || PREFIXES[PREFIXES.length - 1];
}

// One SI value in compact form (no space), e.g. siFormat(0.0015, "s") -> "1.5ms".
export function siFormat(value, unit = "", digits = 4) {
  if (value === 0) return `0${unit}`;
  const [scale, prefix] = prefixFor(Math.abs(value));
  return `${Number((value / scale).toPrecision(digits))}${prefix}${unit}`;
}

// Tick labels sharing one prefix across the axis, with as many decimals as the step needs.
export function siTicks(splits, unit) {
  const finite = splits.filter(Number.isFinite);
  if (!finite.length) return splits.map(() => "");
  const [scale, prefix] = prefixFor(Math.max(...finite.map(Math.abs)));
  const step = finite.length > 1 ? Math.abs(finite[1] - finite[0]) / scale : 0;
  const decimals = step > 0 ? Math.min(6, Math.max(0, Math.ceil(-Math.log10(step) - 1e-9))) : 0;
  return splits.map((v) => `${(v / scale).toFixed(decimals)}${prefix}${unit}`);
}

// Tick labels as plain numbers with a unit and no SI prefix (dB, degrees, radians), with as many
// decimals as the step needs, e.g. plainTicks([-40, -20, 0], "dBV") -> ["-40dBV", "-20dBV", "0dBV"].
export function plainTicks(splits, unit) {
  const finite = splits.filter(Number.isFinite);
  if (!finite.length) return splits.map(() => "");
  const step = finite.length > 1 ? Math.abs(finite[1] - finite[0]) : 0;
  const decimals = step > 0 ? Math.min(6, Math.max(0, Math.ceil(-Math.log10(step) - 1e-9))) : 0;
  return splits.map((v) => `${v.toFixed(decimals)}${unit}`);
}

// One plain value with a unit, e.g. plainFormat(-3.0103, "dBV") -> "-3.01dBV".
export function plainFormat(value, unit = "", digits = 3) {
  if (value === 0) return `0${unit}`;
  const magnitude = Math.abs(value);
  const decimals = magnitude >= 100 ? Math.max(0, digits - 3) : magnitude >= 10 ? Math.max(0, digits - 2) : digits - 1;
  return `${Number(value.toFixed(Math.max(0, decimals)))}${unit}`;
}

// A log axis's ticks. uPlot's own start at the left edge of the view, so a zoomed axis (from
// 37.2Hz, say) gets ticks at 37.2, 47.2, ... and never reaches a decade. These sit at round values
// instead: m x 10^k for m = 1, 2, ... 9 within the view, or at a finer mantissa step (0.5, 0.2,
// 0.1, ...) when that gives fewer than 4 ticks.
const LOG_STEPS = [1, 0.5, 0.2, 0.1, 0.05, 0.02, 0.01, 0.005, 0.002, 0.001];
const MIN_LOG_TICKS = 4;

function logTicksAt(min, max, step) {
  const out = [];
  if (!(min > 0 && max > min)) return out;
  const per = Math.round(1 / step);
  for (let k = Math.floor(Math.log10(min)); k <= Math.floor(Math.log10(max)); k++) {
    const p = 10 ** k;
    for (let j = per; j < 10 * per; j++) {
      const v = Number(((j / per) * p).toPrecision(12));
      if (v >= min * (1 - 1e-9) && v <= max * (1 + 1e-9)) out.push(v);
    }
  }
  return out;
}

// The mantissa step of a log axis over [min, max]: the coarsest that gives enough ticks.
export function logStep(min, max) {
  for (const step of LOG_STEPS) if (logTicksAt(min, max, step).length >= MIN_LOG_TICKS) return step;
  return LOG_STEPS[LOG_STEPS.length - 1];
}

export function logSplits(min, max) { return logTicksAt(min, max, logStep(min, max)); }

// A log axis's labels: one per decade (10Hz, 100Hz, 1kHz, ...) when the view spans more than about
// a decade, at 1, 2 and 5 x 10^k when it spans less, and when zoomed in further (a finer step),
// at every tick, or every other one past 6; blank elsewhere.
export function logTicks(splits, unit, min, max) {
  if (!(min > 0 && max > min)) return splits.map(() => "");
  const span = Math.log10(max / min);
  const step = logStep(min, max);
  const every = splits.length <= 6 ? 1 : 2;
  return splits.map((v) => {
    if (!(v > 0)) return "";
    const m = Number((v / 10 ** Math.floor(Math.log10(v) + 1e-9)).toPrecision(9));
    let shown;
    if (step === 1) shown = span > 1.2 ? m === 1 : m === 1 || m === 2 || m === 5;
    else shown = Math.round(m / step) % every === 0;
    return shown ? siFormat(v, unit) : "";
  });
}

// An ordinal axis's ticks: one at each whole index in [min, max], labelled with `labels[i]` at every
// nth tick, with the smallest n whose labels fit `width` CSS px (measure(text) gives a label's width).
// Returns { splits, labels }, the labels blank between the labelled ticks.
export function ordinalTicks(min, max, labels, width, measure) {
  const splits = [];
  for (let i = Math.max(0, Math.ceil(min - 1e-9)); i <= Math.min(labels.length - 1, Math.floor(max + 1e-9)); i++) splits.push(i);
  if (!splits.length) return { splits, labels: [] };
  const widest = Math.max(1, ...splits.map((i) => measure(String(labels[i])))) + 8;
  const fits = Math.max(1, Math.floor(width / widest));
  const every = Math.max(1, Math.ceil(splits.length / fits));
  return { splits, labels: splits.map((i, k) => (k % every === 0 ? String(labels[i]) : "")) };
}

// The value of the line through (time, values) at t, or null outside it. With `log`, the line is
// straight in log10 of the x value, as a logarithmic axis draws it.
export function interpolate(time, values, t, log = false) {
  const n = time.length;
  if (!n || !(t >= time[0]) || !(t <= time[n - 1])) return null;
  let lo = 0;
  let hi = n - 1;
  while (hi - lo > 1) {
    const mid = (lo + hi) >> 1;
    if (time[mid] <= t) lo = mid; else hi = mid;
  }
  if (time[hi] === t) return values[hi];
  const a = values[lo];
  const b = values[hi];
  if (a === null || b === null || a === undefined || b === undefined) return null;
  const x = log && time[lo] > 0 ? Math.log10 : (v) => v;
  const span = x(time[hi]) - x(time[lo]);
  return span > 0 ? a + (b - a) * (x(t) - x(time[lo])) / span : a;
}

function themeTokens() {
  const style = getComputedStyle(document.documentElement);
  const token = (name) => style.getPropertyValue(name).trim();
  return {
    bg: token("--plot-bg"), grid: token("--plot-grid"), axis: token("--plot-axis"), text: token("--plot-text"), trace: token("--plot-trace"),
    cursor: token("--plot-cursor"), ycursor: token("--plot-ycursor"), crosshair: token("--plot-crosshair"),
    traces: Array.from({ length: TRACE_COLOURS }, (_, i) => token(`--plot-trace-${i}`)),
  };
}

// Grid and tick strategy, kept apart from the colour tokens so another theme only swaps tokens.
const GRID = { width: 1 };
const TICKS = { width: 1, size: 4 };

// overlay = { hover: t | null, hoverValue: v | null, hoverUnit: "V" | "A", x: { x1, x2 } | null,
//             y: { y1, y2, unit } | null, hot: "x1" | "x2" | "y1" | "y2" | null }
// hoverValue is the selected trace's value at the hover time, on the scale of hoverUnit; the Y
// cursors are on the scale of y.unit.
// hot is the cursor under the pointer: it is drawn highlighted and the crosshair lines are not drawn.
const NO_OVERLAY = { hover: null, hoverValue: null, hoverUnit: "V", x: null, y: null, hot: null };

// Draw the crosshair and cursors on the plot's canvas (device px), clipped to the plotting area.
// `rects` is cleared and refilled with each drawn cursor's label rectangle, in CSS px relative to
// the plotting area, so hit-testing matches what is on screen.
function drawOverlay(u, overlay, theme, rects) {
  for (const key of Object.keys(rects)) delete rects[key];
  const { ctx, bbox } = u;
  const dpr = window.devicePixelRatio || 1;
  const left = bbox.left;
  const top = bbox.top;
  const right = left + bbox.width;
  const bottom = top + bbox.height;
  const xPos = (t) => u.valToPos(t, "x", true);
  const yPos = (v, unit) => (u.scales[unit] && u.scales[unit].min != null ? u.valToPos(v, unit, true) : NaN);
  const inX = (p) => p >= left - 0.5 && p <= right + 0.5;
  const inY = (p) => p >= top - 0.5 && p <= bottom + 0.5;
  ctx.save();
  ctx.beginPath();
  ctx.rect(left, top, bbox.width, bbox.height);
  ctx.clip();
  ctx.lineWidth = Math.max(1, dpr);
  ctx.font = `${10 * dpr}px system-ui, sans-serif`;
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  const crosshair = !overlay.hot && !overlay.suppress;
  if (crosshair && overlay.hover !== null && overlay.hover !== undefined) {
    const p = Math.round(xPos(overlay.hover)) + 0.5;
    if (inX(p)) {
      ctx.strokeStyle = theme.crosshair;
      ctx.setLineDash([3 * dpr, 3 * dpr]);
      ctx.beginPath(); ctx.moveTo(p, top); ctx.lineTo(p, bottom); ctx.stroke();
      ctx.setLineDash([]);
    }
    const v = overlay.hoverValue;
    if (v !== null && v !== undefined && Number.isFinite(v)) {
      const q = Math.round(yPos(v, overlay.hoverUnit)) + 0.5;
      if (inY(q)) {
        ctx.strokeStyle = theme.crosshair;
        ctx.setLineDash([3 * dpr, 3 * dpr]);
        ctx.beginPath(); ctx.moveTo(left, q); ctx.lineTo(right, q); ctx.stroke();
        ctx.setLineDash([]);
      }
    }
  }
  const mark = (name, p, vertical, colour) => {
    const hot = overlay.hot === name;
    ctx.globalAlpha = hot ? 1 : DIM_ALPHA;
    ctx.strokeStyle = colour;
    ctx.lineWidth = Math.max(1, dpr) * (hot ? 2 : 1);
    ctx.beginPath();
    if (vertical) { ctx.moveTo(p, top); ctx.lineTo(p, bottom); } else { ctx.moveTo(left, p); ctx.lineTo(right, p); }
    ctx.stroke();
    const text = name.toUpperCase();
    const w = ctx.measureText(text).width + 2 * LABEL_PAD * dpr;
    const h = LABEL_H * dpr;
    const gap = LABEL_GAP * dpr;
    let x;
    let y;
    if (vertical) {
      x = p + gap + w > right ? p - gap - w : p + gap;
      y = bottom - h - gap;
    } else {
      // Y cursor labels sit at the left edge, clear of the legend in the top-right corner.
      x = left + gap;
      y = p - gap - h < top ? p + gap : p - gap - h;
    }
    ctx.globalAlpha = hot ? 0.35 : 0.18;
    ctx.fillStyle = colour;
    ctx.fillRect(x, y, w, h);
    ctx.globalAlpha = 1;
    ctx.fillText(text, x + w / 2, y + h / 2 + 0.5);
    rects[name] = { x: (x - left) / dpr, y: (y - top) / dpr, w: w / dpr, h: h / dpr };
  };
  if (overlay.x) {
    for (const name of ["x1", "x2"]) {
      const p = Math.round(xPos(overlay.x[name])) + 0.5;
      if (inX(p)) mark(name, p, true, theme.cursor);
    }
  }
  if (overlay.y) {
    for (const name of ["y1", "y2"]) {
      const p = Math.round(yPos(overlay.y[name], overlay.y.unit)) + 0.5;
      if (inY(p)) mark(name, p, false, theme.ycursor);
    }
  }
  ctx.globalAlpha = 1;
  ctx.restore();
}

// Whether key a sorts before key b, element by element.
function before(a, b) {
  for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) return a[i] < b[i];
  return false;
}

const AXIS_FONT = "11px system-ui, sans-serif";
const AXIS_GAP = 5; // uPlot's default space between a tick and its label
const Y_AXIS_MIN = 40; // the value axis is never narrower than this, in CSS px
let measurer = null;

// The width the value axis needs for these tick labels, in CSS px: tick, gap, the longest label and
// a little slack on the outer edge.
// The smallest size a plot is drawn at. Below it the tile clips the plot instead of shrinking it:
// uPlot's plotting area is the width less the value axis, and once that goes negative the scale
// flips and the trace is drawn mirrored.
const PLOT_MIN = { width: 120, height: 50 };
const plotSize = (el) => ({ width: Math.max(el.clientWidth, PLOT_MIN.width), height: Math.max(el.clientHeight, PLOT_MIN.height) });

export function yAxisWidth(labels) {
  if (!measurer) measurer = document.createElement("canvas").getContext("2d");
  measurer.font = AXIS_FONT;
  const widest = Math.max(0, ...labels.map((label) => measurer.measureText(String(label)).width));
  return Math.max(Y_AXIS_MIN, Math.ceil(TICKS.size + AXIS_GAP + widest + 4));
}

// The value-axis units of a list of traces ({ unit, hidden }): the first trace's unit on the left,
// the other unit, when any trace has it, on the right.
export function axisUnits(traces) {
  const left = traces.length ? traces[0].unit : "V";
  const other = traces.find((t) => t.unit !== left);
  return { left, right: other ? other.unit : null };
}
const SIDES = { left: 3, right: 1 };
// The band above the plotting area that holds the plot label (study and pointer position), CSS px.
export const LABEL_BAND = 20;
// uPlot's own padding beside a side with no value axis (half its default axis size).
const AUTO_PAD = 25;

// The default spec: a linear time axis in seconds with a grid, SI tick labels on every value scale.
// spec = { xLog, xUnit, grid, format: { [unit]: (splits) => labels }, label: { [unit]: axis title },
//          formatKey: a string that changes whenever `format` does (formats are compared by it) }
// xLabels: an ordinal x axis's value labels (x is then the index into them), or null; markers: draw
// a marker at each data point (an op sweep plot).
export const TIME_SPEC = { xLog: false, xUnit: "s", grid: true, format: {}, label: {}, formatKey: "", xLabels: null, markers: false };
const specOf = (spec) => ({ ...TIME_SPEC, ...(spec || {}) });
const specKey = (s) => JSON.stringify([s.xLog, s.xUnit, s.grid, s.formatKey, s.label, s.xLabels, s.markers]);
const measureAxis = (text) => {
  if (!measurer) measurer = document.createElement("canvas").getContext("2d");
  measurer.font = AXIS_FONT;
  return measurer.measureText(text).width;
};

// traces: [{ unit, hidden, colour?, stroke?, dash? }], one series each (colour: a palette index, the
// series' position by default; stroke: a CSS colour in place of the palette; dash: a dash pattern). axes: { min(side) -> px, report(side, px) } for each
// value axis side ("left" / "right"): each axis is as wide as its labels need (reported through
// `report`), but at least `min(side)`, so tiles can share the widest axes and their plots line up. A
// side without a shown axis is padded to `min(side)` instead. A value scale whose traces are all
// hidden has no range, so uPlot hides its axis.
function plotOptions(theme, size, ranges, overlayOf, traces, rects = {}, axes = null, spec = TIME_SPEC) {
  const { left, right } = axisUnits(traces);
  const shown = (unit) => traces.some((t) => t.unit === unit && !t.hidden);
  const format = (unit) => spec.format[unit] || ((splits) => siTicks(splits, unit));
  const axis = (unit, extra) => ({
    stroke: theme.text, font: AXIS_FONT, gap: AXIS_GAP,
    grid: { ...GRID, stroke: theme.grid, show: spec.grid }, ticks: { ...TICKS, stroke: theme.axis }, border: { show: true, stroke: theme.axis, width: 1 },
    values: (_, splits) => format(unit)(splits), ...extra,
  });
  const valueAxis = (unit, side) => axis(unit, {
    scale: unit, side: SIDES[side],
    // The right axis draws no grid of its own while the left axis (whose grid is the plot's) is
    // shown; with every left-axis trace hidden, it draws the grid.
    ...(side === "right" && (shown(left) || !spec.grid) ? { grid: { show: false } } : {}),
    ...(spec.label[unit] ? { label: spec.label[unit], labelSize: 16, labelFont: AXIS_FONT, labelGap: 0 } : {}),
    size: (_, values) => {
      const need = values ? yAxisWidth(values) : Y_AXIS_MIN;
      if (values && axes) axes.report(side, need);
      return Math.max(need, axes ? axes.min(side) : 0);
    },
  });
  // A log axis can only show a positive range: until one is set, it shows one decade.
  const logRange = () => (ranges.x[0] > 0 && ranges.x[1] > ranges.x[0] ? ranges.x : [1, 10]);
  const scales = { x: spec.xLog ? { distr: 3, log: 10, auto: false, range: logRange } : { time: false, auto: false, range: () => ranges.x } };
  const units = right ? [left, right] : [left];
  // A scale with no range yet (an AC tile's mag and phase before their first fit) shows [0, 1].
  for (const unit of units) scales[unit] = { auto: false, range: () => (shown(unit) ? ranges[unit] || (ranges[unit] = [0, 1]) : [null, null]) };
  const strokeOf = (t, i) => t.stroke || theme.traces[(t.colour ?? i) % TRACE_COLOURS] || theme.trace;
  // An ordinal x axis: ticks at the whole indices, labelled with the values that fit.
  let ordinal = { splits: [], labels: [] };
  const xTicks = spec.xLabels
    ? { splits: (u, __, min, max) => { ordinal = ordinalTicks(min, max, spec.xLabels, u.bbox.width / (window.devicePixelRatio || 1), measureAxis); return ordinal.splits; },
        values: (_, splits) => splits.map((v) => ordinal.labels[ordinal.splits.indexOf(v)] ?? "") }
    : null;
  const pad = (side) => (_, __, sides) => (sides[SIDES[side]] ? 0 : Math.max(AUTO_PAD, axes ? axes.min(side) : 0));
  return {
    width: size.width, height: size.height,
    legend: { show: false },
    cursor: { show: true, x: false, y: false, points: { show: false }, drag: { x: false, y: false, setScale: false } },
    select: { show: false },
    padding: [LABEL_BAND, pad("right"), null, pad("left")],
    scales,
    series: [{}, ...traces.map((t, i) => ({
      scale: t.unit, show: !t.hidden, stroke: strokeOf(t, i), width: LINE_WIDTH,
      points: spec.markers ? { show: true, size: MARKER_SIZE, width: 1, stroke: strokeOf(t, i), fill: strokeOf(t, i) } : { show: false },
      ...(t.dash ? { dash: t.dash } : {}),
    }))],
    axes: [
      axis(spec.xUnit, { size: 36,
        ...(spec.xLog ? { splits: (_, __, min, max) => logSplits(min, max) } : {}),
        values: (u, splits) => (spec.xLog ? logTicks(splits, spec.xUnit, u.scales.x.min, u.scales.x.max) : siTicks(splits, spec.xUnit)),
        ...(xTicks || {}) }),
      ...units.map((unit, i) => valueAxis(unit, i ? "right" : "left")),
    ],
    hooks: { draw: [(u) => drawOverlay(u, overlayOf(), theme, rects)] },
  };
}

// Data for uPlot: the time array, then one values array per trace (all null where none was given).
function aligned(data, count) {
  const time = data[0] || [];
  return [time, ...Array.from({ length: count }, (_, i) => data[i + 1] || time.map(() => null))];
}

// el: the container to fill. handlers: { onXRange(min, max), onYRange(unit, min, max), onFit(),
// yPannable(unit), selectedUnit(), onHover(t | null), onHot(name | null), onCursorDrag(name, value),
// onCursorRelease(name), onAxisWidth({ left, right }), onLayout(left, width, top) }; name is x1, x2, y1 or
// y2. onHot reports the cursor under the pointer, or being dragged. selectedUnit is the unit of the
// selected trace, whose scale Shift+wheel zooms. onAxisWidth reports the width each side's value-axis
// labels need (0 for a side with no shown axis); setAxisMin sets the widths they are drawn at no less
// than. onLayout reports the plotting area's left edge, width and top edge (CSS px) when they change.
// traces: [{ unit, hidden, colour?, dash? }], one per series in order (see setTraces). spec: see TIME_SPEC.
// dash: true for the plain dashed pattern, or a pattern ([] or absent for solid).
const dashOf = (dash) => (Array.isArray(dash) ? (dash.length ? dash : null) : dash ? [6, 3] : null);
const seriesSpec = (t) => ({ unit: t.unit, hidden: Boolean(t.hidden), colour: t.colour, stroke: t.stroke || null, dash: dashOf(t.dash) });
const sameStyle = (a, b) => a.unit === b.unit && a.colour === b.colour && a.stroke === b.stroke && JSON.stringify(a.dash) === JSON.stringify(b.dash);
export function createWaveformPlot(el, handlers, initialTraces = [{ unit: "V", hidden: false }], initialSpec = TIME_SPEC) {
  let traces = initialTraces.map(seriesSpec);
  let spec = specOf(initialSpec);
  let data = aligned([], traces.length);
  const ranges = { x: [0, 1], V: [0, 1], A: [0, 1] };
  // The x axis's coordinate: log10 of the value on a log axis, so zoom and pan act on ratios there.
  const fx = (v) => (spec.xLog ? Math.log10(v) : v);
  const ix = (v) => (spec.xLog ? 10 ** v : v);
  let overlay = NO_OVERLAY;
  let dragging = false; // a cursor drag is in progress; hot stays on the dragged cursor
  let hot = null; // the cursor under the pointer here, or being dragged
  let recent = ["x2", "x1", "y2", "y1"]; // most recently dragged first, to break ties between overlapping cursors
  const rects = {};
  const axisMin = { left: 0, right: 0 }; // each side is drawn at least this wide (the widest among aligned tiles)
  const labelNeed = { left: 0, right: 0 }; // the width each side's labels last needed
  let axisNeed = { left: 0, right: 0 }; // the widths reported: 0 for a side whose axis is not shown
  let layout = [0, 0, 0];
  const yAxis = { min: (side) => axisMin[side], report: (side, px) => { labelNeed[side] = px; } };
  let u = null;
  let box = null;
  let focused = null; // the highlighted series (indices into traces), or null
  const listeners = [];

  const units = () => { const { left, right } = axisUnits(traces); return right ? [left, right] : [left]; };
  const shownUnits = () => units().filter((unit) => traces.some((t) => t.unit === unit && !t.hidden));
  const hasScale = (unit) => Boolean(u && u.scales[unit] && u.scales[unit].min != null);

  // After each draw: the needs of the shown axes, and the plotting area's position.
  function afterDraw(plot) {
    const shownSide = (i) => Boolean(plot.axes[i] && plot.axes[i].show && plot.axes[i]._show);
    const next = { left: shownSide(1) ? labelNeed.left : 0, right: shownSide(2) ? labelNeed.right : 0 };
    if (next.left !== axisNeed.left || next.right !== axisNeed.right) {
      axisNeed = next;
      if (handlers.onAxisWidth) handlers.onAxisWidth({ ...next });
    }
    const dpr = window.devicePixelRatio || 1;
    const box = [Math.round(plot.bbox.left / dpr), Math.round(plot.bbox.width / dpr), Math.round(plot.bbox.top / dpr)];
    if (box.some((v, i) => v !== layout[i])) { layout = box; if (handlers.onLayout) handlers.onLayout(...box); }
  }

  function build() {
    const theme = themeTokens();
    el.style.background = theme.bg;
    const size = plotSize(el);
    labelNeed.left = 0; labelNeed.right = 0;
    const opts = plotOptions(theme, size, ranges, drawState, traces, rects, yAxis, spec);
    opts.hooks.draw.push(afterDraw);
    data = aligned(data, traces.length);
    u = new uPlot(opts, data, el);
    bind(u.over);
    applyFocus();
  }

  // Draw the focused series thicker and the others faded; with none focused, every series as usual.
  function applyFocus() {
    if (!u) return;
    u.series.forEach((series, i) => {
      if (i === 0) return;
      const on = focused !== null && focused.includes(i - 1);
      series.width = focused === null ? LINE_WIDTH : on ? FOCUS_WIDTH : LINE_WIDTH;
      series.alpha = focused === null || on ? 1 : UNFOCUSED_ALPHA;
      if (spec.markers && series.points) series.points.size = focused !== null && on ? FOCUS_MARKER_SIZE : MARKER_SIZE;
    });
    u.redraw(true, false);
  }

  // The shown series whose drawn value at the pointer's x is nearest the pointer, or null.
  function nearest(p) {
    if (!u || !data[0] || !data[0].length) return null;
    const idx = u.posToIdx(p.px);
    let best = null;
    traces.forEach((t, i) => {
      if (t.hidden || !hasScale(t.unit)) return;
      const v = data[i + 1] && data[i + 1][idx];
      if (v === null || v === undefined || !Number.isFinite(v)) return;
      const distance = Math.abs(u.valToPos(v, t.unit) - p.py);
      if (!best || distance < best.distance) best = { index: i, distance };
    });
    return best ? best.index : null;
  }
  function rebuild() { unbindAll(); if (u) u.destroy(); build(); }

  function on(target, type, fn, opts) { target.addEventListener(type, fn, opts); listeners.push([target, type, fn, opts]); }
  function unbindAll() { for (const [t, type, fn, opts] of listeners.splice(0)) t.removeEventListener(type, fn, opts); }

  // Pointer position in the plotting area, in px and in time; value(unit) is the value there on a scale.
  function at(event) {
    const rect = u.over.getBoundingClientRect();
    const px = event.clientX - rect.left;
    const py = event.clientY - rect.top;
    return { px, py, t: u.posToVal(px, "x"), value: (unit) => u.posToVal(py, unit), w: rect.width, h: rect.height };
  }

  // What the overlay draws: a cursor hot in another tile of the group stays highlighted only if it
  // is an X cursor, since those are shared; the crosshair is hidden for any hot cursor.
  function drawState() {
    const shared = overlay.hot && overlay.hot[0] === "x" ? overlay.hot : null;
    return { ...overlay, hot: hot || shared, suppress: Boolean(hot || overlay.hot) };
  }

  function setHot(name) {
    if (name === hot) return;
    hot = name;
    handlers.onHot(name);
    if (u) u.redraw(false, false);
  }

  // The nearest shown cursor within reach of the pointer (CSS px in the plotting area), or null.
  // A press on a label counts as distance 0. Ties: X before Y, then the most recently dragged.
  function cursorAt(p) {
    const reach = window.matchMedia("(pointer: coarse)").matches ? GRAB_PX_COARSE : GRAB_PX;
    let best = null;
    for (const name of ["x1", "x2", "y1", "y2"]) {
      const axis = name[0];
      const group = overlay[axis];
      if (!group) continue;
      const scale = axis === "x" ? "x" : group.unit;
      if (axis === "y" && !hasScale(scale)) continue;
      const pos = u.valToPos(group[name], scale);
      if (!(pos >= -1 && pos <= (axis === "x" ? p.w : p.h) + 1)) continue;
      const r = rects[name];
      const onLabel = r && p.px >= r.x && p.px <= r.x + r.w && p.py >= r.y && p.py <= r.y + r.h;
      const distance = onLabel ? 0 : Math.abs((axis === "x" ? p.px : p.py) - pos);
      if (distance > reach) continue;
      const key = [distance, axis === "x" ? 0 : 1, recent.indexOf(name)];
      if (!best || before(key, best.key)) best = { name, key };
    }
    return best ? best.name : null;
  }

  function bind(over) {
    on(over, "wheel", (event) => {
      event.preventDefault();
      const delta = event.deltaY || event.deltaX;
      if (!delta) return;
      const factor = delta > 0 ? ZOOM_STEP : 1 / ZOOM_STEP;
      const p = at(event);
      if (event.shiftKey) {
        const unit = handlers.selectedUnit();
        if (!hasScale(unit)) return;
        const v = p.value(unit);
        const [y0, y1] = ranges[unit];
        handlers.onYRange(unit, v - (v - y0) * factor, v + (y1 - v) * factor);
        return;
      }
      const [x0, x1] = ranges.x.map(fx);
      const at0 = fx(p.t);
      handlers.onXRange(ix(at0 - (at0 - x0) * factor), ix(at0 + (x1 - at0) * factor));
    }, { passive: false });

    on(over, "pointermove", (event) => {
      const p = at(event);
      handlers.onHover(p.t);
      if (event.buttons) return;
      const name = cursorAt(p);
      setHot(name);
      over.style.cursor = name ? (name[0] === "x" ? "ew-resize" : "ns-resize") : "";
    });
    on(over, "pointerleave", () => { handlers.onHover(null); if (!dragging) setHot(null); over.style.cursor = ""; });

    on(over, "pointerdown", (event) => {
      if (event.button !== 0) return;
      event.preventDefault();
      try { over.setPointerCapture(event.pointerId); } catch { /* pointer already gone; listeners still work */ }
      const start = at(event);
      const startX = [...ranges.x];
      const boxing = event.ctrlKey || event.metaKey;
      const cursor = boxing ? null : cursorAt(start);
      if (cursor) { dragging = true; recent = [cursor, ...recent.filter((n) => n !== cursor)]; setHot(cursor); }
      // Each zoomed value axis pans along with time.
      const panY = !boxing && !cursor ? shownUnits().filter((unit) => handlers.yPannable(unit)).map((unit) => [unit, [...ranges[unit]]]) : [];
      const boxUnits = boxing ? shownUnits().filter(hasScale).map((unit) => [unit, start.value(unit)]) : [];
      if (boxing) {
        box = document.createElement("div");
        box.className = "plot-box";
        over.appendChild(box);
      }
      const move = (e) => {
        const p = at(e);
        if (cursor) { handlers.onCursorDrag(cursor, cursor[0] === "x" ? p.t : p.value(overlay.y.unit)); return; }
        if (boxing) {
          Object.assign(box.style, {
            left: `${Math.min(start.px, p.px)}px`, top: `${Math.min(start.py, p.py)}px`,
            width: `${Math.abs(p.px - start.px)}px`, height: `${Math.abs(p.py - start.py)}px`,
          });
          return;
        }
        const dt = ((p.px - start.px) / start.w) * (fx(startX[1]) - fx(startX[0]));
        handlers.onXRange(ix(fx(startX[0]) - dt), ix(fx(startX[1]) - dt));
        for (const [unit, startY] of panY) {
          const dv = ((p.py - start.py) / start.h) * (startY[1] - startY[0]);
          handlers.onYRange(unit, startY[0] + dv, startY[1] + dv);
        }
      };
      const up = (e) => {
        over.removeEventListener("pointermove", move);
        over.removeEventListener("pointerup", up);
        over.removeEventListener("pointercancel", up);
        if (!cursor && !boxing && handlers.onPick) {
          const p = at(e);
          if (Math.abs(p.px - start.px) < CLICK_PX && Math.abs(p.py - start.py) < CLICK_PX) handlers.onPick(nearest(p));
        }
        if (cursor) {
          dragging = false;
          handlers.onCursorRelease(cursor);
          const p = at(e);
          setHot(p.px >= 0 && p.py >= 0 && p.px <= p.w && p.py <= p.h ? cursorAt(p) : null);
          return;
        }
        if (!boxing) return;
        box.remove(); box = null;
        const p = at(e);
        if (Math.abs(p.px - start.px) < BOX_MIN_PX || Math.abs(p.py - start.py) < BOX_MIN_PX) return;
        // Every shown value axis zooms to the box's vertical span on its own scale.
        const ends = boxUnits.map(([unit, v0]) => [unit, v0, p.value(unit)]);
        handlers.onXRange(Math.min(start.t, p.t), Math.max(start.t, p.t));
        for (const [unit, v0, v1] of ends) handlers.onYRange(unit, Math.min(v0, v1), Math.max(v0, v1));
      };
      over.addEventListener("pointermove", move);
      over.addEventListener("pointerup", up);
      over.addEventListener("pointercancel", up);
    });

    on(over, "dblclick", (event) => { event.preventDefault(); handlers.onFit(); });
  }

  // The scales' range functions return ranges[key], so setScale just makes uPlot re-read them.
  const rescale = (key) => { if (u && u.scales[key]) u.setScale(key, { min: ranges[key][0], max: ranges[key][1] }); };

  const scheme = window.matchMedia("(prefers-color-scheme: dark)");
  const onScheme = () => rebuild();
  scheme.addEventListener("change", onScheme);

  const observer = new ResizeObserver(() => {
    if (u && el.clientWidth > 0 && el.clientHeight > 0) u.setSize(plotSize(el));
  });
  observer.observe(el);

  build();

  return {
    // Resetting scales re-reads the range functions (so the ranges are kept) and recomputes the
    // visible sample window; setData(data, false) would leave the window from before the data arrived.
    // valuesList: one array per trace, in order (null for a trace with no data).
    setData(time, valuesList) { data = aligned([time, ...valuesList.map((v) => v || null)], traces.length); u.setData(data); },
    // The traces ({ unit, hidden }) in order. A change in their number or units rebuilds the plot
    // (the data is kept for the traces that are still there by position; set it again after); a
    // change in which are hidden only shows or hides series, and the axes whose traces are all hidden.
    setTraces(next) {
      const wanted = next.map(seriesSpec);
      const same = wanted.length === traces.length
        && wanted.every((t, i) => sameStyle(t, traces[i]));
      const changed = wanted.map((t, i) => same && t.hidden !== traces[i].hidden);
      const old = traces;
      traces = wanted;
      if (!same) { data = aligned([data[0]], traces.length); rebuild(); return; }
      if (!changed.some(Boolean)) return;
      const axesBefore = old.map((t) => t.unit).filter((unit, i, all) => all.indexOf(unit) === i).map((unit) => old.some((t) => t.unit === unit && !t.hidden));
      const axesAfter = units().map((unit) => traces.some((t) => t.unit === unit && !t.hidden));
      // Hiding or showing a whole axis changes the layout; rebuilding keeps the axis sizes right.
      if (axesBefore.some((shownBefore, i) => shownBefore !== axesAfter[i])) { rebuild(); return; }
      changed.forEach((c, i) => { if (c) u.setSeries(i + 1, { show: !traces[i].hidden }); });
    },
    // A new spec (x scale, grid, tick formats) rebuilds the plot; the data and ranges are kept.
    setSpec(next) {
      const wanted = specOf(next);
      if (specKey(wanted) === specKey(spec)) return;
      spec = wanted;
      rebuild();
    },
    setX(min, max) { ranges.x = [min, max]; rescale("x"); },
    setY(unit, min, max) { ranges[unit] = [min, max]; rescale(unit); },
    // Highlight some series (indices into the traces) or none (null or empty).
    setFocus(indices) {
      const list = Array.isArray(indices) ? indices.filter((i) => Number.isInteger(i) && i >= 0 && i < traces.length) : [];
      const next = list.length ? list : null;
      if (JSON.stringify(next) === JSON.stringify(focused)) return;
      focused = next;
      applyFocus();
    },
    // Redraw the crosshair and cursors only; the trace paths are kept.
    setOverlay(next) { overlay = { ...NO_OVERLAY, ...next }; if (u) u.redraw(false, false); },
    get data() { return data; },
    get xRange() { return ranges.x; },
    yRange(unit) { return ranges[unit] || [0, 1]; },
    // An x value's position, in CSS pixels from the plotting area's left edge (NaN before the first draw).
    xToPx(v) { return u ? u.valToPos(v, "x") : NaN; },
    // A value's position on the unit's axis, in CSS pixels from the plotting area's top (NaN while it has no scale).
    yToPx(v, unit) { return u && u.scales[unit] && u.scales[unit].min != null ? u.valToPos(v, unit) : NaN; },
    // Draw each side's value axis at least px wide ({ left, right }); the axes are re-measured and the plot re-laid out.
    setAxisMin(next) {
      const left = (next && next.left) || 0;
      const right = (next && next.right) || 0;
      if (left === axisMin.left && right === axisMin.right) return;
      axisMin.left = left; axisMin.right = right;
      if (u) u.redraw(false, true);
    },
    get axisNeed() { return { ...axisNeed }; },
    // The plotting area's left edge within the container (the left value axis width), in CSS px.
    get plotTop() { return Math.round(u ? u.bbox.top / (window.devicePixelRatio || 1) : 0); },
    get plotLeft() { return Math.round(u ? u.bbox.left / (window.devicePixelRatio || 1) : 0); },
    get plotWidth() { return Math.round(u ? u.bbox.width / (window.devicePixelRatio || 1) : el.clientWidth); },
    // A PNG of the plot as shown, in the light theme, with the cursors but no crosshair, under a title
    // and, with several visible traces, a key. labels: each trace's name, in order.
    // strokes: light-theme colours to draw the series in, in place of their own (a family's gradient);
    // legend: a family's legend ({ chips: [{ label, colour, dash, failed }] } or { bar: { stops, name,
    // first, last, marks } }), drawn in place of the key.
    toPng({ title, labels = [], readout = [], strokes = null, legend = null }) {
      const size = { width: el.clientWidth, height: el.clientHeight };
      const drawn = strokes ? traces.map((t, i) => (strokes[i] ? { ...t, stroke: strokes[i] } : t)) : traces;
      return renderPng(size, data, ranges, { ...overlay, hover: null, hot: null }, title, drawn, labels, { ...axisMin }, spec, readout, legend);
    },
    destroy() {
      scheme.removeEventListener("change", onScheme);
      observer.disconnect();
      unbindAll();
      if (u) u.destroy();
      u = null;
    },
  };
}

const TITLE_PX = 24;
const KEY_SWATCH_PX = 14;
const KEY_GAP_PX = 14;
const READOUT_PX = 18;

// Draw the cursor readout under the plot: one line per entry of `readout`
// ({ colour, name, items: [{ label, text, cls }] }), its fields lined up in columns as in the tile.
function drawReadout(ctx, readout, top, dpr) {
  ctx.font = `${11 * dpr}px ui-monospace, monospace`;
  const bold = `600 ${11 * dpr}px ui-monospace, monospace`;
  const pad = 10 * dpr;
  const gap = 4 * dpr;
  const columns = Math.max(...readout.map((line) => line.items.length));
  const nameWidth = Math.max(0, ...readout.map((line) => { ctx.font = bold; return line.name ? ctx.measureText(line.name).width : 0; }));
  const labelWidths = [];
  const textWidths = [];
  for (let k = 0; k < columns; k += 1) {
    ctx.font = bold;
    labelWidths.push(Math.max(0, ...readout.map((line) => (line.items[k] ? ctx.measureText(line.items[k].label).width : 0))));
    ctx.font = `${11 * dpr}px ui-monospace, monospace`;
    textWidths.push(Math.max(0, ...readout.map((line) => (line.items[k] ? ctx.measureText(line.items[k].text).width : 0))));
  }
  const colours = { xc: LIGHT_TOKENS.cursor, yc: LIGHT_TOKENS.ycursor };
  readout.forEach((line, row) => {
    const y = top + (row + 0.5) * READOUT_PX * dpr;
    let x = 8 * dpr;
    if (line.name) { ctx.font = bold; ctx.fillStyle = LIGHT_TOKENS.traces[(line.colour || 0) % TRACE_COLOURS]; ctx.fillText(line.name, x, y); }
    x += nameWidth;
    line.items.forEach((item, k) => {
      x += pad;
      ctx.font = bold; ctx.fillStyle = colours[item.cls] || LIGHT_TOKENS.axis; ctx.fillText(item.label, x, y);
      x += labelWidths[k] + gap;
      ctx.font = `${11 * dpr}px ui-monospace, monospace`; ctx.fillStyle = LIGHT_TOKENS.text;
      ctx.fillText(item.text, x + textWidths[k] - ctx.measureText(item.text).width, y); // right-aligned
      x += textWidths[k];
    });
    for (let k = line.items.length; k < columns; k += 1) x += pad + labelWidths[k] + gap + textWidths[k];
  });
}

// Redraw the plot offscreen in LIGHT_TOKENS and compose it under a title (and a key of the visible
// traces when there are several), with the cursor readout below it when there is one; resolves to a PNG Blob.
async function renderPng(size, data, ranges, overlay, title, traces, labels, axisMin, spec = TIME_SPEC, readout = [], legend = null) {
  const holder = document.createElement("div");
  Object.assign(holder.style, { position: "fixed", left: "-10000px", top: "0", width: `${size.width}px`, height: `${size.height}px` });
  document.body.appendChild(holder);
  try {
    let drawn;
    const ready = new Promise((resolve) => { drawn = resolve; });
    const copy = Object.fromEntries(Object.entries(ranges).map(([key, range]) => [key, [...range]]));
    const axes = { min: (side) => axisMin[side] || 0, report: () => {} };
    const opts = plotOptions(LIGHT_TOKENS, size, copy, () => overlay, traces, {}, axes, spec);
    opts.padding[0] = null; // the PNG has its own title row instead of the label band
    opts.hooks.draw.push(() => drawn());
    const u = new uPlot(opts, data, holder);
    await ready;
    const source = u.ctx.canvas;
    const dpr = window.devicePixelRatio || 1;
    const visible = traces.map((t, i) => ({ ...t, i: t.colour ?? i, label: labels[i] || "" })).filter((t) => !t.hidden);
    const rows = legend || visible.length > 1 ? 2 : 1;
    const head = Math.round(TITLE_PX * dpr) * rows;
    const foot = readout.length ? Math.round(READOUT_PX * dpr) * readout.length + Math.round(4 * dpr) : 0;
    const canvas = document.createElement("canvas");
    canvas.width = source.width;
    canvas.height = source.height + head + foot;
    const ctx = canvas.getContext("2d");
    ctx.fillStyle = LIGHT_TOKENS.bg;
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.fillStyle = LIGHT_TOKENS.text;
    ctx.font = `${12 * dpr}px system-ui, sans-serif`;
    ctx.textBaseline = "middle";
    ctx.fillText(title, 8 * dpr, (TITLE_PX * dpr) / 2);
    if (legend) {
      drawLegend(ctx, legend, TITLE_PX * dpr * 1.5, dpr, canvas.width);
    } else if (rows > 1) {
      // The key: a short line in each visible trace's colour, then its name.
      let x = 8 * dpr;
      const y = TITLE_PX * dpr * 1.5;
      ctx.font = `${11 * dpr}px ui-monospace, monospace`;
      ctx.lineWidth = 2 * dpr;
      for (const t of visible) {
        const colour = LIGHT_TOKENS.traces[t.i % TRACE_COLOURS];
        ctx.strokeStyle = colour;
        ctx.setLineDash(t.dash ? [6 * dpr, 3 * dpr] : []);
        ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(x + KEY_SWATCH_PX * dpr, y); ctx.stroke();
        ctx.setLineDash([]);
        x += (KEY_SWATCH_PX + 4) * dpr;
        ctx.fillStyle = colour;
        ctx.fillText(t.label, x, y);
        x += ctx.measureText(t.label).width + KEY_GAP_PX * dpr;
      }
    }
    ctx.drawImage(source, 0, head);
    if (readout.length) {
      ctx.fillStyle = LIGHT_TOKENS.grid;
      ctx.fillRect(0, head + source.height, canvas.width, Math.max(1, Math.round(dpr)));
      ctx.textBaseline = "middle";
      drawReadout(ctx, readout, head + source.height + Math.round(4 * dpr), dpr);
    }
    u.destroy();
    return await new Promise((resolve, reject) => canvas.toBlob((blob) => (blob ? resolve(blob) : reject(new Error("PNG encoding failed"))), "image/png"));
  } finally {
    holder.remove();
  }
}

// A family's legend on one row at height y: chips (a line in each curve's colour and dash, then its
// value; a failed curve's value struck through), or a colour bar labelled with the axis name and the
// first and last values, with a tick per shown curve.
function drawLegend(ctx, legend, y, dpr, width) {
  ctx.font = `${11 * dpr}px ui-monospace, monospace`;
  ctx.textBaseline = "middle";
  let x = 8 * dpr;
  if (legend.bar) {
    const { stops, name, first, last, marks = [] } = legend.bar;
    ctx.fillStyle = LIGHT_TOKENS.text;
    ctx.fillText(`${name}: ${first}`, x, y);
    x += ctx.measureText(`${name}: ${first}`).width + 6 * dpr;
    const barW = Math.min(160 * dpr, Math.max(60 * dpr, width / 4));
    const gradient = ctx.createLinearGradient(x, 0, x + barW, 0);
    stops.forEach((colour, i) => gradient.addColorStop(stops.length > 1 ? i / (stops.length - 1) : 0, colour));
    ctx.fillStyle = gradient;
    ctx.fillRect(x, y - 4 * dpr, barW, 8 * dpr);
    ctx.fillStyle = LIGHT_TOKENS.text;
    for (const m of marks) ctx.fillRect(x + m * barW - 0.5 * dpr, y + 4 * dpr, Math.max(1, dpr), 3 * dpr);
    ctx.fillText(String(last), x + barW + 6 * dpr, y);
    return;
  }
  ctx.lineWidth = 2 * dpr;
  for (const chip of legend.chips || []) {
    ctx.strokeStyle = chip.colour;
    ctx.setLineDash((chip.dash || []).map((d) => d * dpr));
    ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(x + KEY_SWATCH_PX * dpr, y); ctx.stroke();
    ctx.setLineDash([]);
    x += (KEY_SWATCH_PX + 4) * dpr;
    ctx.fillStyle = chip.failed ? LIGHT_TOKENS.axis : chip.colour;
    ctx.fillText(chip.label, x, y);
    const w = ctx.measureText(chip.label).width;
    if (chip.failed) ctx.fillRect(x, y, w, Math.max(1, dpr));
    x += w + KEY_GAP_PX * dpr;
  }
}

// A voltage range that fits `values` with a margin; a flat trace gets a visible band around it.
export function fitRange(values) {
  let min = Infinity;
  let max = -Infinity;
  for (const v of values) { if (v === null || !Number.isFinite(v)) continue; if (v < min) min = v; if (v > max) max = v; }
  if (!Number.isFinite(min)) return [-1, 1];
  if (max - min < 1e-12 * Math.max(1, Math.abs(max))) {
    const pad = Math.max(0.5, Math.abs(max) * 0.1);
    return [min - pad, max + pad];
  }
  const pad = (max - min) * 0.05;
  return [min - pad, max + pad];
}
