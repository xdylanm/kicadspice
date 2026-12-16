// Family-of-curves plots of a tran or ac sweep: the sweep's axes as it ran, each tile's roles (one
// family axis or none, every other axis a slice at one value), the family subset and its thinning,
// and the curves' colours. Pure functions on plain objects; no Vue.
import { activeAxes, columnName, spiceNumber } from "./sweep.js";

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
  return String(text).split(", ").map((part) => {
    if (!PLAIN.test(part) || part.split(".")[1].length <= 3) return part;
    const v = Number(part);
    return String(Number(Math.abs(v) < 0.1 ? v.toPrecision(3) : v.toFixed(3)));
  }).join(", ");
}

export function valueText(axis, point) {
  const values = point && point.values;
  if (!values || axis.columns.some((c) => !(c in values))) return null;
  return axis.columns.map((c) => String(values[c])).join(", ");
}

// The enabled axes of the sweep as it ran, in sweep order: { key (its first column), columns, name,
// values (the value texts seen in the finished points, in point order), numeric }. An axis is
// numeric when it has one target and every value reads as a SPICE number.
export function sweepAxes(ranStudy, points = []) {
  const axes = activeAxes(ranStudy && ranStudy.sweep)
    .map((axis) => (Array.isArray(axis.targets) ? axis.targets.map(columnName) : []))
    .filter((columns) => columns.length)
    .map((columns) => ({ key: columns[0], columns, name: columns.join(", "), values: [], numeric: false }));
  if (!axes.length && points.length) {
    for (const column of Object.keys(points[0].values || {})) axes.push({ key: column, columns: [column], name: column, values: [], numeric: false });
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
  return Object.keys(out).length ? out : null;
}
