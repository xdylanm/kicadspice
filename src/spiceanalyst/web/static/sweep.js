// A study's `sweep` in the config editor: the expansion rules of spiceanalyst/sweep.py (point counts and
// writing a range out as a list), the keys that tie a sweep target to a parameter grid line, and the
// edits the Parameters and Sweep sections make. Pure functions on plain objects; no Vue.
import { probesOf, probeLabel } from "./probes.js";

// --- SPICE numbers and value text (as cli.spice_number and sweep.format_* do) ---
const SPICE_NUMBER = /^([+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)([A-Za-z]*)$/;
const SCALE = { t: 1e12, g: 1e9, k: 1e3, m: 1e-3, u: 1e-6, n: 1e-9, p: 1e-12, f: 1e-15 };
const STEP_TOLERANCE = 1e-9;
export const POINT_LIMIT = 100;
export const RESERVED_COLUMNS = ["point", "time", "frequency"];

// The number a value stands for (a JSON number, or text such as "10k" or "1Meg"), else null.
export function spiceNumber(value) {
  if (typeof value === "number") return Number.isFinite(value) ? value : null;
  if (typeof value !== "string") return null;
  const match = SPICE_NUMBER.exec(value.trim());
  if (!match) return null;
  const number = Number(match[1]);
  const suffix = match[2].toLowerCase();
  if (suffix.startsWith("meg")) return number * 1e6;
  if (suffix.startsWith("mil")) return number * 25.4e-6;
  return number * (SCALE[suffix.slice(0, 1)] ?? 1);
}

// A generated value as netlist text: C's "%.12g" (up to 12 significant digits, no trailing zeros).
export function formatGenerated(x) {
  if (x === 0 || Object.is(x, -0)) return "0";
  const [mantissa, expText] = x.toExponential(11).split("e");
  const exp = Number(expText);
  const strip = (s) => (s.includes(".") ? s.replace(/0+$/, "").replace(/\.$/, "") : s);
  if (exp < -4 || exp >= 12) return `${strip(mantissa)}e${exp < 0 ? "-" : "+"}${String(Math.abs(exp)).padStart(2, "0")}`;
  const text = strip(x.toFixed(11 - exp));
  return text === "-0" ? "0" : text;
}

// A `values` item as netlist text: text as given, a number as JSON writes it.
export const formatGiven = (value) => (typeof value === "string" ? value : String(value));

// What a typed list item or range input is saved as: a JSON number when it is a plain decimal
// number, else the text (trimmed).
const PLAIN_NUMBER = /^[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?$/;
export function itemFromText(text) {
  const t = String(text ?? "").trim();
  return PLAIN_NUMBER.test(t) && Number.isFinite(Number(t)) ? Number(t) : t;
}

// A value as the Sweep section shows it: text as given; a number as JSON writes it, except that a
// nonzero number smaller than 1e-2 in size is shown in scientific notation (0.0001 as "1e-4").
export function displayValue(value) {
  if (value === undefined || value === null) return "";
  if (typeof value !== "number") return String(value);
  return value !== 0 && Math.abs(value) < 1e-2 ? value.toExponential() : String(value);
}

// --- axes ---
const RANGE_KEYS = ["start", "stop", "step", "num", "scale"];
export const isEnabled = (axis) => axis.enabled !== false;
export const activeAxes = (sweep) => (Array.isArray(sweep) ? sweep.filter(isEnabled) : []);

// "step", "lin", "log" or "list", read from the axis's keys.
export function axisMode(axis) {
  if ("values" in axis) return "list";
  if ("step" in axis) return "step";
  return axis.scale === "log" ? "log" : "lin";
}

// The axis's values, each a list of netlist text with one item per target, or null when its
// inputs don't give any (the CLI would reject it).
export function axisValues(axis) {
  const targets = Array.isArray(axis.targets) ? axis.targets.length : 0;
  if ("values" in axis) {
    if (!Array.isArray(axis.values)) return null;
    if (targets <= 1) return axis.values.map((item) => [formatGiven(item)]);
    return axis.values.map((item) => (Array.isArray(item) ? item.map(formatGiven) : [formatGiven(item)]));
  }
  const start = spiceNumber(axis.start);
  const stop = spiceNumber(axis.stop);
  if (start === null || stop === null) return null;
  if ("step" in axis) {
    const step = spiceNumber(axis.step);
    if (step === null || step === 0 || (stop - start) * step < 0) return null;
    const count = Math.floor((stop - start) / step + STEP_TOLERANCE) + 1;
    return Array.from({ length: count }, (_, k) => [formatGenerated(start + k * step)]);
  }
  const num = axis.num;
  if (typeof num !== "number" || !Number.isInteger(num) || num < 2) return null;
  if (axis.scale === "log") {
    if (start === 0 || stop === 0 || (start < 0) !== (stop < 0)) return null;
    const sign = start < 0 ? -1 : 1;
    const low = Math.log10(Math.abs(start)), high = Math.log10(Math.abs(stop));
    return Array.from({ length: num }, (_, i) => [formatGenerated(sign * 10 ** (low + (high - low) * i / (num - 1)))]);
  }
  if (axis.scale !== undefined && axis.scale !== "lin") return null;
  return Array.from({ length: num }, (_, i) => [formatGenerated(start + (stop - start) * i / (num - 1))]);
}

export function axisLength(axis) {
  const values = axisValues(axis);
  return values && values.length ? values.length : null;
}

// The title bar summary: "(none)", "off", "11 points", "1 point", "3 × 11 = 33 points" or with "?".
// `warn` is true above the CLI's point limit.
export function pointSummary(sweep) {
  if (!Array.isArray(sweep) || !sweep.length) return { text: "(none)", total: 0, warn: false };
  const active = activeAxes(sweep);
  if (!active.length) return { text: "off", total: 0, warn: false };
  const counts = active.map(axisLength);
  const total = counts.includes(null) ? null : counts.reduce((a, b) => a * b, 1);
  const shown = (n) => (n === null ? "?" : String(n));
  const points = (n) => (n === 1 ? "1 point" : `${shown(n)} points`);
  const text = counts.length === 1 ? points(total) : `${counts.map(shown).join(" × ")} = ${points(total)}`;
  return { text, total, warn: total !== null && total > POINT_LIMIT };
}

// Whether a range input can't be used: start, stop and step must read as numbers, num must be a
// whole number of at least 2 (as sweep.py requires).
export function rangeFieldBad(axis, key) {
  if (!(key in axis)) return false;
  if (key === "num") return !(typeof axis.num === "number" && Number.isInteger(axis.num) && axis.num >= 2);
  return spiceNumber(axis[key]) === null;
}

// A folded axis's one-line summary, e.g. "lin: 100m..2 7pts", "step: 0..1 by 0.25 5pts",
// "list: 1, 2, 5, … 11pts", or "list: (1, 2), (3, 4), … 4pts" for an axis with several targets.
export function axisSummary(axis) {
  const n = axisLength(axis);
  const pts = n === null ? "?pts" : n === 1 ? "1pt" : `${n}pts`;
  if (!Array.isArray(axis.targets)) return pts;
  if (axis.targets.length > 1) {
    const rows = Array.isArray(axis.values) ? axis.values : [];
    const shown = rows.slice(0, 3).map((row) => `(${(Array.isArray(row) ? row : [row]).map(displayValue).join(", ")})`);
    return `list: ${shown.join(", ")}${rows.length > 3 ? ", …" : ""} ${pts}`;
  }
  const mode = axisMode(axis);
  if (mode === "list") {
    const values = Array.isArray(axis.values) ? axis.values : [];
    const head = values.slice(0, 3).map(displayValue).join(", ");
    return `list: ${head}${values.length > 3 ? ", …" : ""} ${pts}`;
  }
  const range = `${displayValue(axis.start)}..${displayValue(axis.stop)}`;
  return mode === "step" ? `step: ${range} by ${displayValue(axis.step)} ${pts}` : `${mode}: ${range} ${pts}`;
}

// --- targets, column names and grid lines ---
// A target's output column name, as sweep.column_name gives it.
export function columnName(target) {
  if (typeof target.name === "string" && target.name.trim()) return target.name;
  return generatedName(target);
}
// What the UI calls a target: its trimmed label, else its column name (sweep.display_name).
export function displayName(target) {
  if (typeof target.label === "string" && target.label.trim()) return target.label.trim();
  return columnName(target);
}
export function generatedName(target) {
  if ("model" in target) return `${target.model}.${target.param}`;
  if (!("ref" in target)) return String(target.param ?? "");
  if ("param" in target) return `${target.ref}.${target.param}`;
  return target.field === "value" ? String(target.ref) : `${target.ref}.${target.field}`;
}

// The key a target and a grid line share (lowercase): p:<param>, m:<model>:<param>, e:<ref>:=<field>
// or e:<ref>:<param>. The "=" keeps a part's own value/dc/ac apart from a param spelled the same.
export function targetKey(target) {
  const l = (v) => String(v ?? "").toLowerCase();
  if ("model" in target) return `m:${l(target.model)}:${l(target.param)}`;
  if (!("ref" in target)) return `p:${l(target.param)}`;
  if ("field" in target) return `e:${l(target.ref)}:=${l(target.field)}`;
  return `e:${l(target.ref)}:${l(target.param)}`;
}

// The target a grid line sets. `kind` is "E", "M" or "P"; `line` is { slot, name } as the grid's
// entrySettings gives it (slot "value"/"dc"/"ac" for a part's own keys, "param" otherwise).
export function targetForLine(kind, target, line) {
  if (kind === "P") return { param: target };
  if (kind === "M") return { model: target, param: line.name };
  if (line.slot === "param") return { ref: target, param: line.name };
  return { ref: target, field: line.slot };
}
export const lineKey = (kind, target, line) => targetKey(targetForLine(kind, target, line));

// Where a key sits in the sweep: { axis, target } indexes, or null.
export function findTarget(sweep, key) {
  if (!Array.isArray(sweep)) return null;
  for (let a = 0; a < sweep.length; a++) {
    const targets = Array.isArray(sweep[a].targets) ? sweep[a].targets : [];
    for (let t = 0; t < targets.length; t++) if (targetKey(targets[t]) === key) return { axis: a, target: t };
  }
  return null;
}

// The targets no grid line sets: [{ axis, target, key }], given the keys of every grid line.
export function unlinkedTargets(sweep, lineKeys) {
  const keys = new Set(lineKeys);
  const out = [];
  (Array.isArray(sweep) ? sweep : []).forEach((axis, a) => (axis.targets || []).forEach((target, t) => {
    const key = targetKey(target);
    if (!keys.has(key)) out.push({ axis: a, target: t, key });
  }));
  return out;
}

// The study's probe columns, as the sweep table names them (ac probes have _re and _im columns).
export function probeColumns(study) {
  const labels = ["voltage", "current"].flatMap((kind) => probesOf(study, kind).map((p) => probeLabel(p, kind)));
  return study.type === "ac" ? labels.flatMap((l) => [`${l}_re`, `${l}_im`]) : labels;
}

// Each clashing target's problem, keyed "axis:target": a column name used twice (in any axis,
// disabled ones too), a reserved name, or a probe's column.
export function nameClashes(study) {
  const sweep = Array.isArray(study.sweep) ? study.sweep : [];
  const probes = new Set(probeColumns(study));
  const byName = new Map();
  sweep.forEach((axis, a) => (axis.targets || []).forEach((target, t) => {
    const name = columnName(target);
    if (!byName.has(name)) byName.set(name, []);
    byName.get(name).push(`${a}:${t}`);
  }));
  const problems = {};
  for (const [name, where] of byName) {
    let problem = null;
    if (RESERVED_COLUMNS.includes(name)) problem = `${name} is reserved for an output column; choose another name.`;
    else if (probes.has(name)) problem = `${name} is also a probe's column; choose another name.`;
    else if (where.length > 1) problem = `${name} is used by ${where.length} targets; column names must be unique.`;
    if (problem) for (const w of where) problems[w] = problem;
  }
  return problems;
}

// --- edits (each mutates the study or axis it is given) ---
// Sets a target's column name; an empty name removes it, so the generated name applies.
export function setTargetName(target, text) {
  const name = String(text ?? "").trim();
  if (name) target.name = name; else delete target.name;
}

// Sets a target's display label (trimmed); an empty label removes it, so the column name shows.
export function setTargetLabel(target, text) {
  const label = String(text ?? "").trim();
  if (label) target.label = label; else delete target.label;
}

export function setEnabled(axis, on) {
  if (on) delete axis.enabled; else axis.enabled = false;
}

// The axis's values as rows of items, one per target (a one-target axis's items are wrapped).
const rowsOf = (axis) => (axis.targets.length <= 1 ? (axis.values || []).map((v) => [v]) : (axis.values || []).map((r) => (Array.isArray(r) ? r : [r])));
const setRows = (axis, rows) => { axis.values = axis.targets.length <= 1 ? rows.map((r) => r[0]) : rows; };

// Turns a range axis into a list of its values (an empty list when its range gives none).
function rangeToList(axis) {
  const values = axisValues(axis);
  for (const k of RANGE_KEYS) delete axis[k];
  axis.values = values ? values.map((row) => itemFromText(row[0])) : [];
}

// Changes a one-target axis's mode: a range written out as a list; start and stop kept between range
// modes; a list's first and last values kept as start and stop when they read as numbers.
export function setMode(axis, mode) {
  const from = axisMode(axis);
  if (from === mode || axis.targets.length > 1) return;
  if (mode === "list") { rangeToList(axis); return; }
  if (from === "list") {
    const values = Array.isArray(axis.values) ? axis.values : [];
    const first = values[0], last = values[values.length - 1];
    const ok = (v) => v !== undefined && spiceNumber(v) !== null;
    delete axis.values;
    axis.start = ok(first) ? first : "";
    axis.stop = ok(last) ? last : "";
    const n = values.length >= 2 ? values.length : 2;
    if (mode === "step") {
      const step = ok(first) && ok(last) && values.length >= 2 ? (spiceNumber(last) - spiceNumber(first)) / (values.length - 1) : null;
      axis.step = step ? itemFromText(formatGenerated(step)) : "";
    } else axis.num = n;
  } else if (mode === "step") {
    const count = axisLength(axis);
    const start = spiceNumber(axis.start), stop = spiceNumber(axis.stop);
    delete axis.num; delete axis.scale;
    axis.step = count && count >= 2 && start !== null && stop !== null && stop !== start
      ? itemFromText(formatGenerated((stop - start) / (count - 1))) : "";
  } else if (from === "step") {
    axis.num = axisLength(axis) || 2;
    delete axis.step;
  }
  if (mode === "log") axis.scale = "log"; else delete axis.scale;
}

// Sets a range input as typed: start, stop and step as numbers or SPICE text; num as a whole number.
export function setRangeField(axis, key, text) {
  const t = String(text ?? "").trim();
  if (key === "num") axis.num = /^\d+$/.test(t) ? Number(t) : t;
  else axis[key] = itemFromText(t);
}

// Sets list item (row, column) as typed.
export function setItem(axis, row, column, text) {
  const rows = rowsOf(axis);
  if (!rows[row]) return;
  rows[row] = rows[row].slice();
  rows[row][column] = itemFromText(text);
  setRows(axis, rows);
}

// The parts of comma-separated text between its top-level commas, untrimmed: a comma inside `{…}`
// or `(…)` belongs to its part, so `1k, {max(n,m)*1k}` is two parts. Brackets of either kind count
// as one nesting depth, which never drops below 0, so a stray closer does not hide later commas.
export function splitTopLevel(text) {
  const parts = [];
  let depth = 0, start = 0;
  const s = String(text ?? "");
  for (let i = 0; i < s.length; i++) {
    const c = s[i];
    if (c === "{" || c === "(") depth++;
    else if (c === "}" || c === ")") depth = Math.max(0, depth - 1);
    else if (c === "," && depth === 0) { parts.push(s.slice(start, i)); start = i + 1; }
  }
  parts.push(s.slice(start));
  return parts;
}

// A one-target list as one comma-separated text field: the items as displayValue shows them.
export const listText = (axis) => (Array.isArray(axis.values) ? axis.values.map(displayValue).join(", ") : "");

// Sets a one-target list from comma-separated text, split at its top-level commas. Empty items are dropped; an item whose text is
// unchanged (it matches an item not yet used) keeps its saved value and type, and any other is saved
// as itemFromText reads it.
export function setListText(axis, text) {
  const pool = (Array.isArray(axis.values) ? axis.values : []).slice();
  const items = splitTopLevel(text).map((t) => t.trim()).filter((t) => t !== "");
  axis.values = items.map((t) => {
    const i = pool.findIndex((v) => v !== undefined && displayValue(v) === t);
    if (i < 0) return itemFromText(t);
    const kept = pool[i];
    pool[i] = undefined;
    return kept;
  });
}

// Appends a row: `items` (one per target), else a copy of the last row.
export function addRow(axis, items) {
  const rows = rowsOf(axis);
  const row = items ? items.map(itemFromText) : (rows.length ? rows[rows.length - 1].slice() : axis.targets.map(() => ""));
  rows.push(row);
  setRows(axis, rows);
}

export function removeRow(axis, row) {
  const rows = rowsOf(axis);
  rows.splice(row, 1);
  setRows(axis, rows);
}

// Adds a target to an axis, filling its column with `nominal` on every row; a range becomes a list first.
function addTarget(axis, target, nominal) {
  if (axisMode(axis) !== "list") rangeToList(axis);
  const rows = rowsOf(axis);
  axis.targets.push(target);
  setRows(axis, rows.map((r) => [...r, itemFromText(nominal)]));
}

// Takes target `t` off axis `a`, dropping its column; an axis left with no targets is removed, and
// a sweep left with no axes is deleted from the study.
function detach(study, a, t) {
  const axis = study.sweep[a];
  if (axis.targets.length <= 1) {
    study.sweep.splice(a, 1);
    if (!study.sweep.length) delete study.sweep;
    return;
  }
  const rows = rowsOf(axis);
  axis.targets.splice(t, 1);
  setRows(axis, rows.map((r) => r.filter((_, i) => i !== t)));
}

// Puts the line with `target` on axis `to`: an index, "new" (a new axis at the end) or null (fixed).
// `nominal` is the line's value, used for the new axis's one value or the new column.
export function assignLine(study, target, to, nominal) {
  const key = targetKey(target);
  const at = findTarget(study.sweep, key);
  if (at && at.axis === to) return;
  const destination = typeof to === "number" && Array.isArray(study.sweep) ? study.sweep[to] : null;
  let kept = { ...target };
  if (at) {
    const old = study.sweep[at.axis].targets[at.target];
    if (old.name) kept.name = old.name;
    if (old.label) kept.label = old.label;
    detach(study, at.axis, at.target);
  }
  if (to === null) return;
  if (to === "new" || !destination) {
    if (!Array.isArray(study.sweep)) study.sweep = [];
    study.sweep.push({ targets: [kept], values: [itemFromText(nominal)] });
    return;
  }
  addTarget(destination, kept, nominal);
}

export function removeAxis(study, a) {
  study.sweep.splice(a, 1);
  if (!study.sweep.length) delete study.sweep;
}

// After a grid line's key changes, points its target at the line's new target (keeping its name and label).
export function retarget(study, oldKey, newTarget) {
  const at = findTarget(study.sweep, oldKey);
  if (!at || targetKey(newTarget) === oldKey && sameTarget(study.sweep[at.axis].targets[at.target], newTarget)) return false;
  const targets = study.sweep[at.axis].targets;
  const { name, label } = targets[at.target];
  targets[at.target] = { ...newTarget, ...(name ? { name } : {}), ...(label ? { label } : {}) };
  return true;
}
const sameTarget = (a, b) => JSON.stringify({ ...a, name: undefined, label: undefined }) === JSON.stringify({ ...b, name: undefined, label: undefined });

// After a grid line is removed, takes its target off its axis.
export function untarget(study, key) {
  const at = findTarget(study.sweep, key);
  if (!at) return false;
  detach(study, at.axis, at.target);
  return true;
}
