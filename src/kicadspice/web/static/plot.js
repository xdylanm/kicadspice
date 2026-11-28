// One waveform plot (one probe against time) on uPlot, with map-like navigation and an overlay
// of the hover crosshair and the X / Y cursors.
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

// The light theme's plot colours, for PNG export whatever theme is active. Keep in sync with the
// --plot-* tokens in app.css (custom properties of an inactive theme cannot be read).
export const LIGHT_TOKENS = {
  bg: "#ffffff", grid: "#e6e9ee", axis: "#9aa3b2", text: "#4b5563", trace: "#1d4ed8",
  cursor: "#c2410c", ycursor: "#047857", crosshair: "#6b7280",
};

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

// The value of the line through (time, values) at t, or null outside it.
export function interpolate(time, values, t) {
  const n = time.length;
  if (!n || !(t >= time[0]) || !(t <= time[n - 1])) return null;
  let lo = 0;
  let hi = n - 1;
  while (hi - lo > 1) {
    const mid = (lo + hi) >> 1;
    if (time[mid] <= t) lo = mid; else hi = mid;
  }
  if (time[hi] === t) return values[hi];
  const span = time[hi] - time[lo];
  return span > 0 ? values[lo] + (values[hi] - values[lo]) * (t - time[lo]) / span : values[lo];
}

function themeTokens() {
  const style = getComputedStyle(document.documentElement);
  const token = (name) => style.getPropertyValue(name).trim();
  return {
    bg: token("--plot-bg"), grid: token("--plot-grid"), axis: token("--plot-axis"), text: token("--plot-text"), trace: token("--plot-trace"),
    cursor: token("--plot-cursor"), ycursor: token("--plot-ycursor"), crosshair: token("--plot-crosshair"),
  };
}

// Grid and tick strategy, kept apart from the colour tokens so another theme only swaps tokens.
const GRID = { width: 1 };
const TICKS = { width: 1, size: 4 };

// overlay = { hover: t | null, hoverValue: v | null, x: { x1, x2 } | null, y: { y1, y2 } | null,
//             hot: "x1" | "x2" | "y1" | "y2" | null }
// hot is the cursor under the pointer: it is drawn highlighted and the crosshair lines are not drawn.
const NO_OVERLAY = { hover: null, hoverValue: null, x: null, y: null, hot: null };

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
  const yPos = (v) => u.valToPos(v, "y", true);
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
      const q = Math.round(yPos(v)) + 0.5;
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
      x = right - w - gap;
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
      const p = Math.round(yPos(overlay.y[name])) + 0.5;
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

// yAxis: { min() -> px, report(px) }. The value axis is as wide as its labels need (reported through
// `report`), but at least `min()`, so tiles can share the widest axis and their plots line up.
function plotOptions(theme, size, ranges, overlayOf, unit = "V", rects = {}, yAxis = null) {
  const axis = (unit, extra) => ({
    stroke: theme.text, font: AXIS_FONT, gap: AXIS_GAP,
    grid: { ...GRID, stroke: theme.grid }, ticks: { ...TICKS, stroke: theme.axis }, border: { show: true, stroke: theme.axis, width: 1 },
    values: (_, splits) => siTicks(splits, unit), ...extra,
  });
  return {
    width: size.width, height: size.height,
    legend: { show: false },
    cursor: { show: true, x: false, y: false, points: { show: false }, drag: { x: false, y: false, setScale: false } },
    select: { show: false },
    scales: { x: { time: false, auto: false, range: () => ranges.x }, y: { auto: false, range: () => ranges.y } },
    series: [{}, { stroke: theme.trace, width: 1.25, points: { show: false } }],
    axes: [axis("s", { size: 36 }), axis(unit, {
      size: (_, values) => {
        const need = values ? yAxisWidth(values) : Y_AXIS_MIN;
        if (values && yAxis) yAxis.report(need);
        return Math.max(need, yAxis ? yAxis.min() : 0);
      },
    })],
    hooks: { draw: [(u) => drawOverlay(u, overlayOf(), theme, rects)] },
  };
}

// el: the container to fill. handlers: { onXRange(min, max), onYRange(min, max), onFit(), yPannable(),
// onHover(t | null), onHot(name | null), onCursorDrag(name, value), onCursorRelease(name), onAxisWidth(px),
// onLayout(left, width) }; name is x1, x2, y1 or y2. onHot reports the cursor under the pointer, or
// being dragged. onAxisWidth reports the width the value axis's labels need; setAxisMin sets the width
// it is drawn at no less than. onLayout reports the plotting area's left edge and width (CSS px) when
// they change.
// unit: the value axis unit, "V" or "A".
export function createWaveformPlot(el, handlers, unit = "V") {
  let data = [[], []];
  const ranges = { x: [0, 1], y: [0, 1] };
  let overlay = NO_OVERLAY;
  let dragging = false; // a cursor drag is in progress; hot stays on the dragged cursor
  let hot = null; // the cursor under the pointer here, or being dragged
  let recent = ["x2", "x1", "y2", "y1"]; // most recently dragged first, to break ties between overlapping cursors
  const rects = {};
  let axisMin = 0; // the value axis is drawn at least this wide (the widest axis among aligned tiles)
  let axisNeed = 0; // the width this plot's value-axis labels need
  let layout = [0, 0];
  const yAxis = {
    min: () => axisMin,
    report: (px) => { if (px !== axisNeed) { axisNeed = px; if (handlers.onAxisWidth) handlers.onAxisWidth(px); } },
  };
  let u = null;
  let box = null;
  const listeners = [];

  function build() {
    const theme = themeTokens();
    el.style.background = theme.bg;
    const size = plotSize(el);
    const opts = plotOptions(theme, size, ranges, drawState, unit, rects, yAxis);
    opts.hooks.draw.push((plot) => {
      const dpr = window.devicePixelRatio || 1;
      const next = [Math.round(plot.bbox.left / dpr), Math.round(plot.bbox.width / dpr)];
      if (next[0] !== layout[0] || next[1] !== layout[1]) { layout = next; if (handlers.onLayout) handlers.onLayout(...next); }
    });
    u = new uPlot(opts, data, el);
    bind(u.over);
  }

  function on(target, type, fn, opts) { target.addEventListener(type, fn, opts); listeners.push([target, type, fn, opts]); }
  function unbindAll() { for (const [t, type, fn, opts] of listeners.splice(0)) t.removeEventListener(type, fn, opts); }

  // Pointer position in the plotting area, in px and in data units.
  function at(event) {
    const rect = u.over.getBoundingClientRect();
    const px = event.clientX - rect.left;
    const py = event.clientY - rect.top;
    return { px, py, t: u.posToVal(px, "x"), v: u.posToVal(py, "y"), w: rect.width, h: rect.height };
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
      const pos = u.valToPos(group[name], axis);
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
      const [x0, x1] = ranges.x;
      const [y0, y1] = ranges.y;
      if (event.shiftKey) handlers.onYRange(p.v - (p.v - y0) * factor, p.v + (y1 - p.v) * factor);
      else handlers.onXRange(p.t - (p.t - x0) * factor, p.t + (x1 - p.t) * factor);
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
      const startY = [...ranges.y];
      const boxing = event.ctrlKey || event.metaKey;
      const cursor = boxing ? null : cursorAt(start);
      if (cursor) { dragging = true; recent = [cursor, ...recent.filter((n) => n !== cursor)]; setHot(cursor); }
      const panY = !boxing && !cursor && handlers.yPannable();
      if (boxing) {
        box = document.createElement("div");
        box.className = "plot-box";
        over.appendChild(box);
      }
      const move = (e) => {
        const p = at(e);
        if (cursor) { handlers.onCursorDrag(cursor, cursor[0] === "x" ? p.t : p.v); return; }
        if (boxing) {
          Object.assign(box.style, {
            left: `${Math.min(start.px, p.px)}px`, top: `${Math.min(start.py, p.py)}px`,
            width: `${Math.abs(p.px - start.px)}px`, height: `${Math.abs(p.py - start.py)}px`,
          });
          return;
        }
        const dt = ((p.px - start.px) / start.w) * (startX[1] - startX[0]);
        handlers.onXRange(startX[0] - dt, startX[1] - dt);
        if (panY) {
          const dv = ((p.py - start.py) / start.h) * (startY[1] - startY[0]);
          handlers.onYRange(startY[0] + dv, startY[1] + dv);
        }
      };
      const up = (e) => {
        over.removeEventListener("pointermove", move);
        over.removeEventListener("pointerup", up);
        over.removeEventListener("pointercancel", up);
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
        handlers.onXRange(Math.min(start.t, p.t), Math.max(start.t, p.t));
        handlers.onYRange(Math.min(start.v, p.v), Math.max(start.v, p.v));
      };
      over.addEventListener("pointermove", move);
      over.addEventListener("pointerup", up);
      over.addEventListener("pointercancel", up);
    });

    on(over, "dblclick", (event) => { event.preventDefault(); handlers.onFit(); });
  }

  // The scales' range functions return ranges.x / ranges.y, so setScale just makes uPlot re-read them.
  const rescale = (key, [min, max]) => { if (u) u.setScale(key, { min, max }); };

  const scheme = window.matchMedia("(prefers-color-scheme: dark)");
  const onScheme = () => { unbindAll(); u.destroy(); build(); };
  scheme.addEventListener("change", onScheme);

  const observer = new ResizeObserver(() => {
    if (u && el.clientWidth > 0 && el.clientHeight > 0) u.setSize(plotSize(el));
  });
  observer.observe(el);

  build();

  return {
    // Resetting scales re-reads the range functions (so the ranges are kept) and recomputes the
    // visible sample window; setData(data, false) would leave the window from before the data arrived.
    setData(time, values) { data = [time, values]; u.setData(data); },
    setX(min, max) { ranges.x = [min, max]; rescale("x", ranges.x); },
    setY(min, max) { ranges.y = [min, max]; rescale("y", ranges.y); },
    // Redraw the crosshair and cursors only; the trace paths are kept.
    setOverlay(next) { overlay = { ...NO_OVERLAY, ...next }; if (u) u.redraw(false, false); },
    get data() { return data; },
    get xRange() { return ranges.x; },
    get yRange() { return ranges.y; },
    // The plotting area's left edge within the container (the value axis width), in CSS px.
    // Draw the value axis at least px wide; the axis is re-measured and the plot re-laid out.
    setAxisMin(px) { if (px !== axisMin) { axisMin = px; if (u) u.redraw(false, true); } },
    get axisNeed() { return axisNeed; },
    get plotLeft() { return Math.round(u ? u.bbox.left / (window.devicePixelRatio || 1) : 0); },
    get plotWidth() { return Math.round(u ? u.bbox.width / (window.devicePixelRatio || 1) : el.clientWidth); },
    // A PNG of the plot as shown, in the light theme, with the cursors but no crosshair, under a title.
    toPng({ title }) { return renderPng({ width: el.clientWidth, height: el.clientHeight }, data, ranges, { ...overlay, hover: null, hot: null }, title, unit); },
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

// Redraw the plot offscreen in LIGHT_TOKENS and compose it under a title; resolves to a PNG Blob.
async function renderPng(size, data, ranges, overlay, title, unit) {
  const holder = document.createElement("div");
  Object.assign(holder.style, { position: "fixed", left: "-10000px", top: "0", width: `${size.width}px`, height: `${size.height}px` });
  document.body.appendChild(holder);
  try {
    let drawn;
    const ready = new Promise((resolve) => { drawn = resolve; });
    const opts = plotOptions(LIGHT_TOKENS, size, { x: [...ranges.x], y: [...ranges.y] }, () => overlay, unit, {});
    opts.hooks.draw.push(() => drawn());
    const u = new uPlot(opts, data, holder);
    await ready;
    const source = u.ctx.canvas;
    const dpr = window.devicePixelRatio || 1;
    const canvas = document.createElement("canvas");
    canvas.width = source.width;
    canvas.height = source.height + Math.round(TITLE_PX * dpr);
    const ctx = canvas.getContext("2d");
    ctx.fillStyle = LIGHT_TOKENS.bg;
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.fillStyle = LIGHT_TOKENS.text;
    ctx.font = `${12 * dpr}px system-ui, sans-serif`;
    ctx.textBaseline = "middle";
    ctx.fillText(title, 8 * dpr, (TITLE_PX * dpr) / 2);
    ctx.drawImage(source, 0, Math.round(TITLE_PX * dpr));
    u.destroy();
    return await new Promise((resolve, reject) => canvas.toBlob((blob) => (blob ? resolve(blob) : reject(new Error("PNG encoding failed"))), "image/png"));
  } finally {
    holder.remove();
  }
}

// A voltage range that fits `values` with a margin; a flat trace gets a visible band around it.
export function fitRange(values) {
  let min = Infinity;
  let max = -Infinity;
  for (const v of values) { if (v < min) min = v; if (v > max) max = v; }
  if (!Number.isFinite(min)) return [-1, 1];
  if (max - min < 1e-12 * Math.max(1, Math.abs(max))) {
    const pad = Math.max(0.5, Math.abs(max) * 0.1);
    return [min - pad, max + pad];
  }
  const pad = (max - min) * 0.05;
  return [min - pad, max + pad];
}
