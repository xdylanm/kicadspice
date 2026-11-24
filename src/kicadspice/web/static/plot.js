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
// Cursor handles, in CSS px: X handles are tabs along the top of the plotting area, Y handles
// along its right edge. A press within HANDLE_SLACK of a handle grabs it.
const HANDLE_W = 22;
const HANDLE_H = 14;
const HANDLE_SLACK = 3;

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

// overlay = { hover: t | null, hoverValue: v | null, x: { x1, x2 } | null, y: { y1, y2 } | null }
const NO_OVERLAY = { hover: null, hoverValue: null, x: null, y: null };

// Draw the crosshair and cursors on the plot's canvas (device px), clipped to the plotting area.
function drawOverlay(u, overlay, theme) {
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
  if (overlay.hover !== null && overlay.hover !== undefined) {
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
  const tab = (x, y, w, h, label, colour) => {
    ctx.fillStyle = colour;
    ctx.fillRect(x, y, w, h);
    ctx.fillStyle = "#ffffff";
    ctx.fillText(label, x + w / 2, y + h / 2 + 0.5);
  };
  if (overlay.x) {
    for (const name of ["x1", "x2"]) {
      const p = Math.round(xPos(overlay.x[name])) + 0.5;
      if (!inX(p)) continue;
      ctx.strokeStyle = theme.cursor;
      ctx.beginPath(); ctx.moveTo(p, top); ctx.lineTo(p, bottom); ctx.stroke();
      tab(p - (HANDLE_W * dpr) / 2, top, HANDLE_W * dpr, HANDLE_H * dpr, name.toUpperCase(), theme.cursor);
    }
  }
  if (overlay.y) {
    for (const name of ["y1", "y2"]) {
      const p = Math.round(yPos(overlay.y[name])) + 0.5;
      if (!inY(p)) continue;
      ctx.strokeStyle = theme.ycursor;
      ctx.beginPath(); ctx.moveTo(left, p); ctx.lineTo(right, p); ctx.stroke();
      tab(right - HANDLE_W * dpr, p - (HANDLE_H * dpr) / 2, HANDLE_W * dpr, HANDLE_H * dpr, name.toUpperCase(), theme.ycursor);
    }
  }
  ctx.restore();
}

function plotOptions(theme, size, ranges, overlayOf, unit = "V") {
  const axis = (unit, extra) => ({
    stroke: theme.text, font: "11px system-ui, sans-serif",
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
    axes: [axis("s", { size: 36 }), axis(unit, { size: 64 })],
    hooks: { draw: [(u) => drawOverlay(u, overlayOf(), theme)] },
  };
}

// el: the container to fill. handlers: { onXRange(min, max), onYRange(min, max), onFit(), yPannable(),
// onHover(t | null), onCursorDrag(name, value), onCursorRelease(name) }; name is x1, x2, y1 or y2.
// unit: the value axis unit, "V" or "A".
export function createWaveformPlot(el, handlers, unit = "V") {
  let data = [[], []];
  const ranges = { x: [0, 1], y: [0, 1] };
  let overlay = NO_OVERLAY;
  let u = null;
  let box = null;
  const listeners = [];

  function build() {
    const theme = themeTokens();
    el.style.background = theme.bg;
    const size = { width: Math.max(el.clientWidth, 50), height: Math.max(el.clientHeight, 50) };
    u = new uPlot(plotOptions(theme, size, ranges, () => overlay, unit), data, el);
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

  // The cursor whose handle is under the pointer (CSS px in the plotting area), or null.
  function handleAt(p) {
    const half = HANDLE_W / 2 + HANDLE_SLACK;
    if (overlay.x && p.py <= HANDLE_H + HANDLE_SLACK) {
      for (const name of ["x2", "x1"]) {
        const pos = u.valToPos(overlay.x[name], "x");
        if (pos >= -1 && pos <= p.w + 1 && Math.abs(p.px - pos) <= half) return name;
      }
    }
    if (overlay.y && p.px >= p.w - HANDLE_W - HANDLE_SLACK) {
      for (const name of ["y2", "y1"]) {
        const pos = u.valToPos(overlay.y[name], "y");
        if (pos >= -1 && pos <= p.h + 1 && Math.abs(p.py - pos) <= HANDLE_H / 2 + HANDLE_SLACK) return name;
      }
    }
    return null;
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
      const name = handleAt(p);
      over.style.cursor = name ? (name[0] === "x" ? "ew-resize" : "ns-resize") : "";
    });
    on(over, "pointerleave", () => { handlers.onHover(null); over.style.cursor = ""; });

    on(over, "pointerdown", (event) => {
      if (event.button !== 0) return;
      event.preventDefault();
      try { over.setPointerCapture(event.pointerId); } catch { /* pointer already gone; listeners still work */ }
      const start = at(event);
      const startX = [...ranges.x];
      const startY = [...ranges.y];
      const boxing = event.ctrlKey || event.metaKey;
      const cursor = boxing ? null : handleAt(start);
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
        if (cursor) { handlers.onCursorRelease(cursor); return; }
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
    if (u && el.clientWidth > 0 && el.clientHeight > 0) u.setSize({ width: el.clientWidth, height: el.clientHeight });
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
    get plotWidth() { return Math.round(u ? u.bbox.width / (window.devicePixelRatio || 1) : el.clientWidth); },
    // A PNG of the plot as shown, in the light theme, with the cursors but no crosshair, under a title.
    toPng({ title }) { return renderPng({ width: el.clientWidth, height: el.clientHeight }, data, ranges, { ...overlay, hover: null }, title); },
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
async function renderPng(size, data, ranges, overlay, title) {
  const holder = document.createElement("div");
  Object.assign(holder.style, { position: "fixed", left: "-10000px", top: "0", width: `${size.width}px`, height: `${size.height}px` });
  document.body.appendChild(holder);
  try {
    let drawn;
    const ready = new Promise((resolve) => { drawn = resolve; });
    const opts = plotOptions(LIGHT_TOKENS, size, { x: [...ranges.x], y: [...ranges.y] }, () => overlay, unit);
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
