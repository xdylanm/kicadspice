// One waveform plot (one probe against time) on uPlot, with map-like navigation.
//
// The plot never changes its own ranges in response to a gesture: it reports the range the
// gesture asks for (onXRange / onYRange / onFit) and the owner applies it with setX / setY. That
// lets the workspace apply a time-axis change to every tile in an x-group through one path.
import uPlot from "./vendor/uPlot.esm.js";

const PREFIXES = [[1e12, "T"], [1e9, "G"], [1e6, "M"], [1e3, "k"], [1, ""], [1e-3, "m"], [1e-6, "µ"], [1e-9, "n"], [1e-12, "p"], [1e-15, "f"]];
const ZOOM_STEP = 1.2;
const BOX_MIN_PX = 4;

function prefixFor(magnitude) {
  if (!(magnitude > 0) || !Number.isFinite(magnitude)) return [1, ""];
  return PREFIXES.find(([scale]) => magnitude >= scale * 0.9995) || PREFIXES[PREFIXES.length - 1];
}

// One SI value, e.g. siFormat(0.0015, "s") -> "1.5 ms".
export function siFormat(value, unit = "", digits = 4) {
  if (value === 0) return `0 ${unit}`.trim();
  const [scale, prefix] = prefixFor(Math.abs(value));
  return `${Number((value / scale).toPrecision(digits))} ${prefix}${unit}`;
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

function themeTokens() {
  const style = getComputedStyle(document.documentElement);
  const token = (name) => style.getPropertyValue(name).trim();
  return { bg: token("--plot-bg"), grid: token("--plot-grid"), axis: token("--plot-axis"), text: token("--plot-text"), trace: token("--plot-trace") };
}

// Grid and tick strategy, kept apart from the colour tokens so another theme only swaps tokens.
const GRID = { width: 1 };
const TICKS = { width: 1, size: 4 };

// el: the container to fill. handlers: { onXRange(min, max), onYRange(min, max), onFit(), yPannable() }.
export function createWaveformPlot(el, handlers) {
  let data = [[], []];
  let x = [0, 1];
  let y = [0, 1];
  let u = null;
  let box = null;
  const listeners = [];

  function options(theme) {
    const axis = (unit, extra) => ({
      stroke: theme.text, font: "11px system-ui, sans-serif",
      grid: { ...GRID, stroke: theme.grid }, ticks: { ...TICKS, stroke: theme.axis }, border: { show: true, stroke: theme.axis, width: 1 },
      values: (_, splits) => siTicks(splits, unit), ...extra,
    });
    return {
      width: Math.max(el.clientWidth, 50), height: Math.max(el.clientHeight, 50),
      legend: { show: false },
      cursor: { show: true, x: false, y: false, points: { show: false }, drag: { x: false, y: false, setScale: false } },
      select: { show: false },
      scales: { x: { time: false, auto: false, range: () => x }, y: { auto: false, range: () => y } },
      series: [{}, { stroke: theme.trace, width: 1.25, points: { show: false } }],
      axes: [axis("s", { size: 36 }), axis("V", { size: 64 })],
    };
  }

  function build() {
    const theme = themeTokens();
    el.style.background = theme.bg;
    u = new uPlot(options(theme), data, el);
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

  function bind(over) {
    on(over, "wheel", (event) => {
      event.preventDefault();
      const delta = event.deltaY || event.deltaX;
      if (!delta) return;
      const factor = delta > 0 ? ZOOM_STEP : 1 / ZOOM_STEP;
      const p = at(event);
      if (event.shiftKey) handlers.onYRange(p.v - (p.v - y[0]) * factor, p.v + (y[1] - p.v) * factor);
      else handlers.onXRange(p.t - (p.t - x[0]) * factor, p.t + (x[1] - p.t) * factor);
    }, { passive: false });

    on(over, "pointerdown", (event) => {
      if (event.button !== 0) return;
      event.preventDefault();
      try { over.setPointerCapture(event.pointerId); } catch { /* pointer already gone; listeners still work */ }
      const start = at(event);
      const startX = [...x];
      const startY = [...y];
      const boxing = event.ctrlKey || event.metaKey;
      const panY = !boxing && handlers.yPannable();
      if (boxing) {
        box = document.createElement("div");
        box.className = "plot-box";
        over.appendChild(box);
      }
      const move = (e) => {
        const p = at(e);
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

  // The scales' range functions return x / y, so setScale just makes uPlot re-read them.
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
    // Resetting scales re-reads the range functions (so x / y are kept) and recomputes the visible
    // sample window; setData(data, false) would leave the window from before the data arrived.
    setData(time, values) { data = [time, values]; u.setData(data); },
    setX(min, max) { x = [min, max]; rescale("x", x); },
    setY(min, max) { y = [min, max]; rescale("y", y); },
    get plotWidth() { return Math.round(u ? u.bbox.width / (window.devicePixelRatio || 1) : el.clientWidth); },
    destroy() {
      scheme.removeEventListener("change", onScheme);
      observer.disconnect();
      unbindAll();
      if (u) u.destroy();
      u = null;
    },
  };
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
