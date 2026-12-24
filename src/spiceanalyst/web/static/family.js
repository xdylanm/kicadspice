// Family-of-curves plots of a tran or ac sweep: the sweep's axes as it ran, each tile's roles (one
// family axis or none, every other axis a slice at one value), the family subset and its thinning,
// and the curves' colours. Pure functions on plain objects; no Vue.
import { activeAxes, columnName, displayName, spiceNumber, splitTopLevel } from "./sweep.js";

export const SOFT_LIMIT = 20; // curves "All" shows before it is thinned
export const CURVE_CAP = 200; // curves one request may ask for
export const LEGEND_CHIPS = 8; // gradient curves the legend shows as chips; above, a colour bar
export const SUBSET_MODES = ["all", "nth", "range", "pick"];
const SCHEMES = ["gradient", "categorical"];

// --- axes ---
// The value of an axis at a point, as text: its columns' values joined with ", " (null when the
// point lacks one of them).
// A swept value for display: a plain decimal with more than 3 decimal places is rounded to 3
// (to 3 significant digits below 0.1, so small values keep their digits); anything else, such as
// `10`, `2k` or `1e-9`, is unchanged. A zipped value ("1k, 1n") is shortened part by part.
const PLAIN = /^[-+]?(\d+\.\d*|\.\d+)$/;
export function shortValue(text) {
  if (text === null || text === undefined) return text;
  // Split at top-level commas only, so a number inside an expression (`{max(a, 0.12345)}`) is left as is.
  return splitTopLevel(text).map((raw) => {
    const lead = raw.match(/^\s*/)[0], part = raw.slice(lead.length);
    if (!PLAIN.test(part) || part.split(".")[1].length <= 3) return raw;
    const v = Number(part);
    return lead + String(Number(Math.abs(v) < 0.1 ? v.toPrecision(3) : v.toFixed(3)));
  }).join(",");
}

export function valueText(axis, point) {
  const values = point && point.values;
  if (!values || axis.columns.some((c) => !(c in values))) return null;
  return axis.columns.map((c) => String(values[c])).join(", ");
}

// Resolves a sweep column to its display name: the current study's target with that column name (any
// axis, enabled or not), else the ran study's, else the column itself. Names only; keys stay columns.
export function displayNames(currentStudy, ranStudy) {
  const mapOf = (study) => {
    const map = new Map();
    for (const axis of Array.isArray(study && study.sweep) ? study.sweep : []) {
      for (const target of Array.isArray(axis.targets) ? axis.targets : []) {
        const column = columnName(target);
        if (!map.has(column)) map.set(column, displayName(target));
      }
    }
    return map;
  };
  const current = mapOf(currentStudy), ran = mapOf(ranStudy);
  return (column) => (current.has(column) ? current.get(column) : ran.has(column) ? ran.get(column) : column);
}

// The enabled axes of the sweep as it ran, in sweep order: { key (its first column), columns, name
// (the columns joined, used in CSV headers), label (the display names joined, via `nameOf`),
// values (the value texts seen in the finished points, in point order), numeric }. An axis is
// numeric when it has one target and every value reads as a SPICE number.
export function sweepAxes(ranStudy, points = [], nameOf = (column) => column) {
  const axes = activeAxes(ranStudy && ranStudy.sweep)
    .map((axis) => (Array.isArray(axis.targets) ? axis.targets.map(columnName) : []))
    .filter((columns) => columns.length)
    .map((columns) => ({ key: columns[0], columns, name: columns.join(", "), label: columns.map(nameOf).join(", "), values: [], numeric: false }));
  if (!axes.length && points.length) {
    for (const column of Object.keys(points[0].values || {})) axes.push({ key: column, columns: [column], name: column, label: nameOf(column), values: [], numeric: false });
  }
  for (const point of points) {
    for (const axis of axes) {
      const text = valueText(axis, point);
      if (text !== null && !axis.values.includes(text)) axis.values.push(text);
    }
  }
  for (const axis of axes) axis.numeric = axis.columns.length === 1 && axis.values.length > 0 && axis.values.every((v) => spiceNumber(v) !== null);
  return axes;
}

// --- roles ---
// A tile's roles from its stored sweep view: the family (an axis key, or null for none) and each
// slice's value. Stored keys or values the axes do not have fall back to the defaults (the first
// axis as the family, each slice at its first value); the stored view itself is not changed.
export function resolveRoles(axes, stored) {
  const view = stored || {};
  const keys = axes.map((a) => a.key);
  let family;
  if (view.family === null) family = null;
  else family = keys.includes(view.family) ? view.family : keys.length ? keys[0] : null;
  const slices = {};
  const saved = view.slices || {};
  for (const axis of axes) {
    if (axis.key === family) continue;
    slices[axis.key] = axis.values.includes(saved[axis.key]) ? saved[axis.key] : axis.values.length ? axis.values[0] : null;
  }
  return { family, slices };
}

// Choose `key` (or null) as the family. The axis leaving the family becomes a slice at the selected
// curve's value; the axis leaving its slice makes its slice value the selected curve. Returns the
// new stored view and the value to select (null when the family is none).
export function setFamily(stored, axes, key, selectedValue) {
  const view = stored || {};
  const roles = resolveRoles(axes, view);
  const slices = { ...(view.slices || {}), ...roles.slices };
  if (roles.family !== null && roles.family !== key) {
    const leaving = axes.find((a) => a.key === roles.family);
    slices[roles.family] = selectedValue !== null && selectedValue !== undefined ? selectedValue : leaving && leaving.values.length ? leaving.values[0] : null;
  }
  let selected = null;
  if (key !== null) {
    selected = key in roles.slices ? roles.slices[key] : selectedValue ?? null;
    delete slices[key];
  }
  return { stored: { ...view, family: key, slices }, selected };
}

// Choose `toKey` in the axis menu of slice `sliceKey`: choosing the family axis swaps the two roles
// (as setFamily(sliceKey)); choosing the slice's own axis, or another slice, changes nothing.
export function setSliceAxis(stored, axes, sliceKey, toKey, selectedValue) {
  const roles = resolveRoles(axes, stored);
  if (toKey === null || toKey !== roles.family) return { stored, selected: selectedValue ?? null };
  return setFamily(stored, axes, sliceKey, selectedValue);
}

// A stored view with slice `key` at `value`.
export function setSlice(stored, key, value) {
  const view = stored || {};
  return { ...view, slices: { ...(view.slices || {}), [key]: value } };
}

// The finished point whose values match the slices and, when there is a family, `familyValue`.
export function pointAt(axes, points, roles, familyValue) {
  return points.find((point) => axes.every((axis) => {
    const want = axis.key === roles.family ? familyValue : roles.slices[axis.key];
    return valueText(axis, point) === want;
  })) || null;
}

// --- subsets ---
function readSubset(subset) {
  const s = subset && SUBSET_MODES.includes(subset.mode) ? subset : { mode: "all" };
  return s;
}

// The indices of `values` a subset chooses, in family order.
export function subsetIndices(values, subset) {
  const s = readSubset(subset);
  const all = values.map((_, i) => i);
  if (s.mode === "nth") {
    const n = Number.isInteger(s.n) && s.n >= 2 ? s.n : 2;
    return everyNth(all, n);
  }
  if (s.mode === "range") {
    let from = values.indexOf(s.from);
    let to = values.indexOf(s.to);
    if (from < 0) from = 0;
    if (to < 0) to = values.length - 1;
    if (from > to) [from, to] = [to, from];
    return all.slice(from, to + 1);
  }
  if (s.mode === "pick") {
    const pick = Array.isArray(s.pick) ? s.pick : [];
    return all.filter((i) => pick.includes(values[i]));
  }
  return all;
}

// Every nth entry of `list`, always keeping its first and last.
export function everyNth(list, n) {
  const out = list.filter((_, i) => i % n === 0);
  if (list.length && out[out.length - 1] !== list[list.length - 1]) out.push(list[list.length - 1]);
  return out;
}

// `indices` thinned to at most `limit` with the smallest n for which every nth (keeping the ends) fits.
export function thin(indices, limit) {
  if (indices.length <= limit) return { indices, thinned: false };
  for (let n = 2; ; n += 1) {
    const out = everyNth(indices, n);
    if (out.length <= limit) return { indices: out, thinned: true };
  }
}

// The family values a tile shows: its subset, thinned to 20 curves for "all" and 200 otherwise.
// Returns { indices, thinned, total }.
export function shownFamily(values, subset) {
  const s = readSubset(subset);
  const picked = subsetIndices(values, s);
  const { indices, thinned } = thin(picked, s.mode === "all" ? SOFT_LIMIT : CURVE_CAP);
  return { indices, thinned, total: values.length };
}

// --- colours ---
// viridis sampled at 64 even stops (matplotlib's map), interpolated linearly between them.
const VIRIDIS = "44015446075a470d6047136548186a481d6f482374482878472d7b46327e453781443b844240864045883e49893d4e8a3a538b38588c365c8d34608d32648e31688e2f6c8e2d708e2c738e2a778e297b8e277f8e26828e24868e238a8d218e8d20928c1f968b1f9a8a1f9e891fa18721a58523a98326ad812ab07f2fb47c35b7793bbb7542be714ac16d52c5695ac86465cb5e6ece5877d15381d34d8bd64695d840a0da39aadc32b5de2bc0df25cae11fd5e21adfe318eae51af4e61efde725".match(/.{6}/g).map((h) => [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16)));
// The part of the map used on each theme, so both ends contrast with the plot's background: the
// light theme drops the pale yellow end, the dark theme the near-black end.
export const GRADIENT_CLIP = { light: [0, 0.82], dark: [0.2, 1] };
const DASHES = [[], [6, 3], [1.5, 3]];

export function viridis(t) {
  const x = Math.min(Math.max(t, 0), 1) * (VIRIDIS.length - 1);
  const i = Math.min(Math.floor(x), VIRIDIS.length - 2);
  const f = x - i;
  const rgb = VIRIDIS[i].map((c, k) => Math.round(c + (VIRIDIS[i + 1][k] - c) * f));
  return "#" + rgb.map((c) => c.toString(16).padStart(2, "0")).join("");
}

// The position along the clipped map of curve `rank` of `count` (a single curve takes the middle).
export function gradientPosition(rank, count, theme = "light") {
  const [lo, hi] = GRADIENT_CLIP[theme] || GRADIENT_CLIP.light;
  const t = count <= 1 ? 0.5 : rank / (count - 1);
  return lo + t * (hi - lo);
}

// A curve's style: { colour } (a CSS colour) for a gradient, { palette } (an index into the trace
// palette) for categorical colours; and its dash pattern (empty for solid).
export function curveStyle(rank, count, scheme, theme = "light") {
  if (scheme === "categorical") return { palette: rank % 8, dash: DASHES[Math.floor(rank / 8) % DASHES.length] };
  return { colour: viridis(gradientPosition(rank, count, theme)), dash: [] };
}

// The colours of the clipped map at `n` even stops, for a colour bar.
export function gradientStops(theme = "light", n = 9) {
  const [lo, hi] = GRADIENT_CLIP[theme] || GRADIENT_CLIP.light;
  return Array.from({ length: n }, (_, i) => viridis(lo + (hi - lo) * (i / (n - 1))));
}

// The default scheme for a family axis: a gradient for a numeric axis, categorical otherwise.
export const defaultScheme = (axis) => (axis && axis.numeric ? "gradient" : "categorical");
export const schemeOf = (stored, axis) => (stored && SCHEMES.includes(stored.colours) ? stored.colours : defaultScheme(axis));

// --- the stored form ---
const isText = (v) => typeof v === "string";
// A tile's stored sweep view, keeping only fields of the right type; null when there is nothing to keep.
export function readSweepView(value) {
  if (!value || typeof value !== "object" || Array.isArray(value)) return null;
  const out = {};
  if (value.family === null || isText(value.family)) out.family = value.family;
  if (value.slices && typeof value.slices === "object" && !Array.isArray(value.slices)) {
    const slices = Object.fromEntries(Object.entries(value.slices).filter(([, v]) => isText(v)));
    if (Object.keys(slices).length) out.slices = slices;
  }
  const s = value.subset;
  if (s && typeof s === "object" && SUBSET_MODES.includes(s.mode)) {
    const subset = { mode: s.mode };
    if (s.mode === "nth" && Number.isInteger(s.n) && s.n >= 2) subset.n = s.n;
    if (s.mode === "range") { if (isText(s.from)) subset.from = s.from; if (isText(s.to)) subset.to = s.to; }
    if (s.mode === "pick" && Array.isArray(s.pick)) subset.pick = s.pick.filter(isText);
    out.subset = subset;
  }
  if (SCHEMES.includes(value.colours)) out.colours = value.colours;
  if (isText(value.x)) out.x = value.x;
  if (["lin", "log", "ordinal"].includes(value.scale)) out.scale = value.scale;
  return Object.keys(out).length ? out : null;
}

// --- op sweep plots ---
// An op sweep plot tile adds an x role: one axis plotted along x, on a lin, log or ordinal scale.
// The family and slices are those of resolveRoles over the other axes.
export const SCALES = ["lin", "log", "ordinal"];

// The roles of an op sweep plot tile: { x, family, slices }. x is the stored x when the sweep has
// it, else the first axis; the family and slices resolve over the axes other than x, so the
// default family is the second axis (none for a one-axis sweep).
export function resolveXRoles(axes, stored) {
  const view = stored || {};
  const keys = axes.map((a) => a.key);
  const x = keys.includes(view.x) ? view.x : keys.length ? keys[0] : null;
  return { x, ...resolveRoles(axes.filter((a) => a.key !== x), view) };
}

// The axes an op tile's family menu and slices work on: every axis but x.
export const otherAxes = (axes, roles) => axes.filter((a) => a.key !== roles.x);

// Choose `key` as x. The roles swap: the old x takes the new x axis's old role (the family, or a
// slice at its first value). The scale goes back to the new axis's default. Returns the new stored view.
export function setX(stored, axes, key) {
  const view = stored || {};
  const roles = resolveXRoles(axes, view);
  if (key === roles.x || !axes.some((a) => a.key === key)) return view;
  const old = axes.find((a) => a.key === roles.x);
  const slices = { ...(view.slices || {}), ...roles.slices };
  delete slices[key];
  let family = roles.family;
  if (key === roles.family) family = roles.x;
  else if (old) slices[old.key] = old.values.length ? old.values[0] : null;
  const next = { ...view, x: key, family, slices };
  delete next.scale;
  return next;
}

// The scales an axis offers: lin and ordinal for a numeric axis (and log when every value is
// positive); ordinal only for a text or zipped axis.
export function scaleOptions(axis) {
  if (!axis || !axis.numeric) return ["ordinal"];
  const positive = axis.values.every((v) => spiceNumber(v) > 0);
  return positive ? ["lin", "log", "ordinal"] : ["lin", "ordinal"];
}
export function resolveScale(axis, stored) {
  const options = scaleOptions(axis);
  return stored && options.includes(stored.scale) ? stored.scale : options[0];
}

// A probe's value at an op sweep point (probe names are case-insensitive); null when the point did
// not finish ok or lacks the probe.
export function probeAt(point, probe, kind) {
  if (!point || point.status !== "ok" || !point.probes) return null;
  const byName = point.probes[kind] || {};
  const key = Object.keys(byName).find((k) => k.toLowerCase() === String(probe).toLowerCase());
  return key === undefined || typeof byName[key] !== "number" ? null : byName[key];
}

// The curves of an op sweep plot. `series` lists the curves: { key, probe, kind, family } (family:
// the family value, for a family axis). Returns:
// - xAxis, and `order`: the x axis's values in plot order (by number for lin/log, axis order for ordinal);
// - x: their positions (numbers, or indices 0..n-1 on an ordinal scale);
// - points: for each x, the finished points at the slice values (any family value, any status);
// - curves: [{ key, values }], one value per x, null where the point failed, is missing or has not finished.
export function xyCurves(axes, points, roles, scale, series) {
  const xAxis = axes.find((a) => a.key === roles.x);
  if (!xAxis) return { xAxis: null, order: [], x: [], points: [], curves: series.map((s) => ({ key: s.key, values: [] })) };
  let order = xAxis.values.slice();
  if (scale !== "ordinal") order = order.filter((v) => spiceNumber(v) !== null).sort((a, b) => spiceNumber(a) - spiceNumber(b));
  const x = order.map((v, i) => (scale === "ordinal" ? i : spiceNumber(v)));
  const sliced = points.filter((p) => axes.every((a) => a.key === roles.x || a.key === roles.family || valueText(a, p) === roles.slices[a.key]));
  const atX = order.map((v) => sliced.filter((p) => valueText(xAxis, p) === v));
  const family = roles.family === null ? null : axes.find((a) => a.key === roles.family);
  const curves = series.map((s) => ({
    key: s.key,
    values: atX.map((list) => {
      const point = family ? list.find((p) => valueText(family, p) === s.family) : list[0];
      return probeAt(point, s.probe, s.kind);
    }),
  }));
  return { xAxis, order, x, points: atX, curves };
}

// A curve's value at x: { value, exact } at a point (exact) or between two joined points
// (interpolated linearly, in log10 x when `log`); null outside its span or across a gap.
export function xyValueAt(x, xs, values, log = false) {
  if (x === null || x === undefined || !Number.isFinite(x)) return null;
  const near = (a, b) => Math.abs(a - b) <= 1e-12 * Math.max(1, Math.abs(a), Math.abs(b));
  for (let i = 0; i < xs.length; i += 1) {
    if (near(x, xs[i])) return values[i] === null || values[i] === undefined ? null : { value: values[i], exact: true };
  }
  for (let i = 0; i + 1 < xs.length; i += 1) {
    const [a, b] = [xs[i], xs[i + 1]];
    if (!(x > Math.min(a, b) && x < Math.max(a, b))) continue;
    const [va, vb] = [values[i], values[i + 1]];
    if (va === null || vb === null || va === undefined || vb === undefined) return null;
    if (log && (a <= 0 || b <= 0 || x <= 0)) return null;
    const f = log ? (Math.log10(x) - Math.log10(a)) / (Math.log10(b) - Math.log10(a)) : (x - a) / (b - a);
    return { value: va + f * (vb - va), exact: false };
  }
  return null;
}

// The index of the ordinal value nearest x, clamped to the axis.
export const snapOrdinal = (x, count) => Math.min(Math.max(Math.round(x), 0), Math.max(count - 1, 0));

function csvField(text) {
  const s = String(text);
  return /[",\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
}

// The CSV of an op sweep plot: x columns (one per target of the x axis, holding the points' value
// texts), then one column per series, named by `series[i].name`; one row per x in `range`
// ([lo, hi] in plot positions, inclusive; null for every x) that has a point at the slice values.
// Cells hold the value at full precision, or are empty. Nothing is interpolated.
export function xyCsv(axes, points, roles, scale, series, range = null) {
  const { xAxis, x, points: atX, curves } = xyCurves(axes, points, roles, scale, series);
  if (!xAxis) return "";
  const lines = [[...xAxis.columns, ...series.map((s) => s.name)].map(csvField).join(",")];
  const [lo, hi] = range ? [Math.min(...range), Math.max(...range)] : [-Infinity, Infinity];
  x.forEach((pos, i) => {
    if (!atX[i].length || pos < lo || pos > hi) return;
    const sample = atX[i][0];
    const cells = xAxis.columns.map((c) => String(sample.values[c]));
    for (const curve of curves) cells.push(curve.values[i] === null ? "" : String(curve.values[i]));
    lines.push(cells.map(csvField).join(","));
  });
  return lines.join("\n") + "\n";
}
