// The results workspace: a layout model of tiles (plain functions, no DOM) and the components
// that render it. Each study has a tab of its own holding its tiles in a split tree of areas, and
// the tabs sit in the tab strips of panes, which split the workspace as areas split a tab.
//
// layout = { version: 4, panes: pnode, activePane: paneId, trees }
// pnode  = { type: "split", dir: "row" | "column", children: [pnode, ...], sizes: [weight, ...] }
//        | { type: "pane", id, tabs: [studyId, ...], active: studyId | null }
//          the pane tree: each pane's tab strip (its order and its active tab). activePane names the
//          pane whose strip shows the accent; its active tab is the study selected in the list.
// trees  = { [studyId]: node | null }                   each tab's split tree (null: an empty tab)
// node   = { type: "split", dir: "row" | "column", children: [node, ...], sizes: [weight, ...] }
//        | { type: "area", id, tiles: [tile, ...], sizes: [weight, ...] }
// tile   = { id, kind: "values", study }
//        | { id, kind: "waveform", study, group, traces: [trace, ...], selected, grid?, ac? }
//          group: x-group id; tiles in one group share time (frequency for an ac study). selected:
//          the selected trace's key. grid: false when the grid is off. ac: an ac study's tile
//          settings { mag: "abs" | "db" | "dbm", r: ohms, phase: "deg" | "rad", xscale: "log" | "lin" },
//          each optional (see acSettings).
// trace  = { probe, kind: "voltage" | "current", hidden, showMag?, showPhase? }      key: "<kind>:<probe>"
//          showMag / showPhase: false when an ac tile hides that part of the trace.
//
// Layouts saved before charts held several traces have one probe per waveform tile ({ probe,
// probeKind }); they load as one-trace tiles. Those saved before current probes have no probeKind
// and read as voltage.
//
// A "row" split puts its children side by side, a "column" split stacks them; an area stacks its
// tiles. `sizes` are flex weights, so parts keep their proportions when the window is resized.
// Every edit ends with normalise(), so the tree has no empty areas, no split with one child, and
// alternates direction from level to level. The tree functions below take one tree's root, and
// treat any node that is not a split as a leaf, so they serve a tab's areas and the panes alike
// (normalisePanes removes empty panes rather than empty areas). Every tile is in its own study's
// tree, tile ids are unique across the layout, and an x-group's tiles all belong to one study.
// Every study's tab is in exactly one pane, and no pane is empty unless it is the only one.
// Moving a tab between panes edits two panes' `tabs` and nothing else: `trees` is kept apart.
//
// Version 3 (one pane, as the root of `panes`) loads as that single pane. Version 2 (one tree for
// every study's tiles) loads as one tab per study, each keeping its tiles' arrangement; version 1
// (a single column of tiles) loads as one area of version 2.
import { markRaw, nextTick } from "./vendor/vue.esm-browser.prod.js";
import { AngleSign, Icon } from "./icons.js";
import { CURVE_CAP, LEGEND_CHIPS, curveStyle, gradientStops, otherAxes, pointAt, probeAt, readSweepView, resolveRoles, resolveScale, resolveXRoles, scaleOptions, schemeOf, setFamily, setSlice, setSliceAxis, setX as setXRole, shortValue, shownFamily, snapOrdinal, displayNames, sweepAxes, valueText, xyCsv, xyCurves, xyValueAt } from "./family.js";
import { LIGHT_TOKENS, TIME_SPEC, TRACE_COLOURS, createWaveformPlot, fitRange, interpolate, plainFormat, plainTicks, siFormat, siTicks } from "./plot.js";
import { PROBE_KINDS, UNIT, probeItems, probeLabel } from "./probes.js";
import { activeAxes } from "./sweep.js";

export const LAYOUT_VERSION = 4;
// A value as JSON with every object's keys sorted, so two versions of a study compare by content:
// the server's copy of a study and the editor's may list the same keys in another order.
export function canonical(value) {
  const sorted = (v) => {
    if (Array.isArray(v)) return v.map(sorted);
    if (v === null || typeof v !== "object") return v;
    return Object.fromEntries(Object.keys(v).sort().map((k) => [k, sorted(v[k])]));
  };
  return JSON.stringify(sorted(value));
}
// A study as JSON for the staleness check: canonical, with the sweep targets' display labels left out,
// because a label is presentation only and never makes a sweep's results out of date.
export function canonicalIgnoringLabels(study) {
  const copy = JSON.parse(JSON.stringify(study));
  for (const axis of Array.isArray(copy.sweep) ? copy.sweep : []) {
    for (const target of Array.isArray(axis && axis.targets) ? axis.targets : []) if (target && typeof target === "object") delete target.label;
  }
  return canonical(copy);
}
// Whether `study` differs from the study as it ran (`ranWith`, canonical JSON), labels aside.
export function ranWithIsStale(ranWith, study) {
  let ran;
  try { ran = JSON.parse(ranWith); } catch { return ranWith !== canonical(study); }
  return canonicalIgnoringLabels(ran) !== canonicalIgnoringLabels(study);
}
export const STATUS_ICON = { idle: null, running: "progress_activity", ok: "check_circle", error: "error" };
// Study types the UI can run.
export const RUNNABLE_TYPES = ["op", "tran", "ac"];
// Study types whose sweeps plot as families of curves.
const FAMILY_TYPES = ["tran", "ac"];
const SWEPT_TYPES = ["tran", "ac", "op"]; // sweeps whose axes a tile can plot
// The most areas a straight line across a tab may cross, across and down; and likewise the most
// panes a line across the workspace may cross (the two are counted separately).
export const CAP = 3;
// The smallest a part may be resized to: across (width) and down (height), in CSS px.
const MIN_ACROSS_PX = 120;
const MIN_DOWN_PX = 80;
// The smallest a pane may be resized to, across and down, in CSS px.
const MIN_PANE_ACROSS_PX = 200;
const MIN_PANE_DOWN_PX = 140;
// Side bar geometry, in CSS px (keep in step with .tile-bar in app.css): its vertical padding, the
// grip and the status slots (each with its gap) and each control (with its gap).
const BAR_PAD = 6;
const BAR_GRIP = 20;
const BAR_STATUS = 20;
const BAR_CONTROL = 24;
// Each tile kind's side bar controls, top to bottom.
const BAR = { waveform: ["group", "fit", "x", "y", "export", "traces", "settings", "up", "down", "close"], values: ["up", "down", "close"],
  sweepValues: ["download", "up", "down", "close"] };
// A sweep's data files, as `spiceanalyst run --sweep` writes them; CSV only for an op study.
const SWEEP_FILES = [["parquet", "Parquet"], ["sidecar", "Sidecar (.sweep.json)"], ["csv", "CSV"]];
const FETCH_DEBOUNCE_MS = 60;
// Dragging a tile: how far the pointer moves before a press becomes a drag, the width of the
// workspace's edge bands, and the widest an area's side band may be (a quarter of its width otherwise).
const DRAG_START_PX = 4;
const EDGE_BAND_PX = 24;
const AREA_BAND_PX = 80;
// Dragging a tab: how far above or below the strip a release still drops, the width of the
// strip's end bands that scroll it, and the most it scrolls per frame there.
const TAB_SLACK_PX = 16;
const TAB_EDGE_PX = 32;
const TAB_SCROLL_PX = 12;
// Dragging a tab onto a pane's body: the widest the band along each of its edges may be (a third of
// the pane's width or height otherwise); in that band the tab splits the pane.
const PANE_BAND_PX = 120;

const newId = () => (window.crypto && crypto.randomUUID ? crypto.randomUUID() : `t${Date.now()}${Math.random().toString(16).slice(2)}`);
const isText = (v) => typeof v === "string";
const sameName = (a, b) => a.toLowerCase() === b.toLowerCase();
const sum = (values) => values.reduce((a, b) => a + b, 0);
const mean = (values) => (values.length ? sum(values) / values.length : 1);
const goodWeight = (w) => typeof w === "number" && Number.isFinite(w) && w > 0;

export const newPane = (tabs = [], active = tabs.length ? tabs[0] : null) => ({ type: "pane", id: newId(), tabs, active });

export function emptyLayout() {
  const pane = newPane();
  return { version: LAYOUT_VERSION, panes: pane, activePane: pane.id, trees: {} };
}

// Every leaf of a tree, in order (depth first: left to right, top to bottom): its areas for a tab's
// tree, its panes for the pane tree.
function leaves(root) {
  if (!root) return [];
  return root.type !== "split" ? [root] : root.children.flatMap(leaves);
}

// Every pane, in tree order, and lookups: the pane holding a study's tab, and a pane by its id.
export const allPanes = (root) => leaves(root);
export const paneOf = (layout, studyId) => allPanes(layout.panes).find((pane) => pane.tabs.includes(studyId)) || null;
export const findPane = (layout, paneId) => allPanes(layout.panes).find((pane) => pane.id === paneId) || null;
// The active pane (the first pane when activePane names none) and its active tab.
export const activePaneOf = (layout) => findPane(layout, layout.activePane) || allPanes(layout.panes)[0] || null;
export function activeTabOf(layout) {
  const pane = activePaneOf(layout);
  return pane && pane.tabs.includes(pane.active) ? pane.active : null;
}
// Make study `studyId`'s tab the active tab of its pane, and that pane the active one (in place).
// Returns the pane, or null when the study has no tab.
export function showTab(layout, studyId) {
  const pane = paneOf(layout, studyId);
  if (!pane) return null;
  if (pane.active !== studyId) pane.active = studyId;
  if (layout.activePane !== pane.id) layout.activePane = pane.id;
  return pane;
}

// Tidy the pane tree in place and return its new root: empty panes are removed as normalise()
// removes empty areas, unless that leaves none, when the first pane is kept (empty).
export function normalisePanes(root) {
  const first = leaves(root)[0];
  return normalise(root, (pane) => !pane.tabs.length) || first;
}

// Reconcile the tabs with the config's studies (in place; returns the layout):
// - a tab whose study is gone (or that repeats an earlier tab) is dropped with its tree, and a pane
//   left empty is removed (see normalisePanes);
// - an activePane that names no pane falls back to the first pane in tree order;
// - a study with no tab gets an empty one at the end of the active pane's strip;
// - each pane's active tab, when it is gone, falls back to the tab at the same place, else the last.
export function syncTabs(layout, studies) {
  const ids = studies.map((s) => s.id);
  const known = new Set(ids);
  const seen = new Set();
  const before = new Map();
  for (const pane of allPanes(layout.panes)) {
    before.set(pane, pane.tabs);
    const tabs = pane.tabs.filter((id) => known.has(id) && !seen.has(id) && seen.add(id));
    if (tabs.length !== pane.tabs.length) pane.tabs = tabs;
  }
  const panes = normalisePanes(layout.panes);
  if (panes !== layout.panes) layout.panes = panes;
  const active = activePaneOf(layout);
  if (layout.activePane !== active.id) layout.activePane = active.id;
  const added = ids.filter((id) => !seen.has(id));
  if (added.length) active.tabs = [...active.tabs, ...added];
  for (const id of Object.keys(layout.trees)) if (!known.has(id)) delete layout.trees[id];
  for (const id of ids) if (!(id in layout.trees)) layout.trees[id] = null;
  for (const pane of allPanes(layout.panes)) {
    const { tabs } = pane;
    if (tabs.includes(pane.active)) continue;
    const old = before.get(pane) || tabs;
    const at = Math.max(0, old.indexOf(pane.active));
    pane.active = tabs.length ? tabs[Math.min(at, tabs.length - 1)] : null;
  }
  return layout;
}

export const newArea = (tiles = [], sizes = tiles.map(() => 1)) => ({ type: "area", id: newId(), tiles, sizes });

// Tidy a tree in place and return its new root (null when every leaf is empty): empty leaves are
// removed (`isEmpty`: by default an area with no tiles), a split with one child is replaced by that
// child, and a split inside a split of the same direction is merged into it, its weights scaled to
// fill the slot it had.
export function normalise(node, isEmpty = (leaf) => !leaf.tiles.length) {
  if (!node) return null;
  if (node.type !== "split") return isEmpty(node) ? null : node;
  const children = [];
  const sizes = [];
  node.children.forEach((child, i) => {
    const kept = normalise(child, isEmpty);
    if (!kept) return;
    const weight = node.sizes[i];
    if (kept.type === "split" && kept.dir === node.dir) {
      const total = sum(kept.sizes);
      kept.children.forEach((grandchild, j) => { children.push(grandchild); sizes.push((weight * kept.sizes[j]) / total); });
    } else {
      children.push(kept);
      sizes.push(weight);
    }
  });
  if (!children.length) return null;
  if (children.length === 1) return children[0];
  node.children = children;
  node.sizes = sizes;
  return node;
}

// Every area, in order (depth first: left to right, top to bottom).
export const allAreas = (root) => leaves(root);
export const allTiles = (root) => allAreas(root).flatMap((area) => area.tiles);
export const areaOf = (root, tileId) => allAreas(root).find((area) => area.tiles.some((tile) => tile.id === tileId)) || null;
export const findArea = (root, areaId) => allAreas(root).find((area) => area.id === areaId) || null;
// The area at the bottom-right corner: the last child at every level.
export function bottomRight(root) {
  let node = root;
  while (node && node.type === "split") node = node.children[node.children.length - 1];
  return node || null;
}
// The split holding `node` directly, or null for the root.
function parentOf(root, node) {
  if (!root || root.type !== "split") return null;
  if (root.children.includes(node)) return root;
  for (const child of root.children) { const found = parentOf(child, node); if (found) return found; }
  return null;
}

// How many leaves (areas or panes) a line across (left to right) or down (top to bottom) the node crosses at most.
export function across(node) {
  if (node.type !== "split") return 1;
  const counts = node.children.map(across);
  return node.dir === "row" ? sum(counts) : Math.max(...counts);
}
export function down(node) {
  if (node.type !== "split") return 1;
  const counts = node.children.map(down);
  return node.dir === "column" ? sum(counts) : Math.max(...counts);
}
export const withinCap = (root) => !root || (across(root) <= CAP && down(root) <= CAP);

// The tree's arrangement of tiles, ignoring area ids and sizes: two layouts that look the same give the same key.
export function shapeKey(node) {
  if (!node) return "";
  if (node.type === "area") return `[${node.tiles.map((tile) => tile.id).join(",")}]`;
  return `${node.dir}(${node.children.map(shapeKey).join(" ")})`;
}
// Likewise for the pane tree: the panes' arrangement and each pane's tabs in order, ignoring pane
// ids, sizes and active tabs.
export function paneShapeKey(node) {
  if (!node) return "";
  if (node.type === "pane") return `[${node.tabs.join(",")}]`;
  return `${node.dir}(${node.children.map(paneShapeKey).join(" ")})`;
}

export const traceKey = (trace) => `${trace.kind}:${trace.probe}`;
const sameTrace = (trace, probe, kind) => trace.kind === kind && sameName(trace.probe, probe);
// Whether a waveform tile shows probe `probe` of kind `kind` as a trace.
export const tileHasTrace = (tile, probe, kind) => tile.kind === "waveform" && tile.traces.some((t) => sameTrace(t, probe, kind));
export const newTrace = (probe, kind) => ({ probe, kind, hidden: false });
// The selected trace of a waveform tile (its first when the stored key matches none).
export const selectedTrace = (tile) => tile.traces.find((t) => traceKey(t) === tile.selected) || tile.traces[0];

// --- AC tiles: settings and the unit conversions they choose ---
const AC_MAGS = ["abs", "db", "dbm"];
const AC_PHASES = ["deg", "rad"];
const AC_SCALES = ["log", "lin"];
export const AC_DEFAULTS = { mag: "db", r: 50, phase: "deg" };
export const isAcStudy = (study) => Boolean(study && study.type === "ac");
export const tileGrid = (tile) => tile.grid !== false;
// A tile's AC settings with the defaults filled in. The frequency axis defaults to logarithmic for
// a dec or oct sweep and linear for a lin one.
export function acSettings(tile, study) {
  const settings = { ...AC_DEFAULTS, ...(tile.ac || {}) };
  if (!AC_SCALES.includes(settings.xscale)) {
    settings.xscale = study && study.analysis && study.analysis.variation === "lin" ? "lin" : "log";
  }
  return settings;
}
// |A| (volts or amperes) in the tile's magnitude unit; null where there is none (0 in dB or dBm).
export function convertMag(v, kind, settings) {
  if (v === null || v === undefined) return null;
  if (settings.mag === "abs") return v;
  if (!(v > 0)) return null;
  if (settings.mag === "db") return 20 * Math.log10(v);
  const watts = kind === "current" ? v * v * settings.r : (v * v) / settings.r;
  return 10 * Math.log10(watts / 1e-3);
}
export const convertPhase = (v, settings) => (v === null || v === undefined ? null : settings.phase === "rad" ? (v * Math.PI) / 180 : v);
export const magUnit = (kind, settings) => {
  if (settings.mag === "abs") return UNIT[kind] || "V";
  if (settings.mag === "db") return kind === "current" ? "dBA" : "dBV";
  return "dBm";
};
export const phaseUnit = (settings) => (settings.phase === "rad" ? "rad" : "°");
// A converted magnitude or phase as text.
export const formatMag = (v, kind, settings) => {
  if (v === null || v === undefined || !Number.isFinite(v)) return "—";
  return settings.mag === "abs" ? siFormat(v, magUnit(kind, settings)) : plainFormat(v, magUnit(kind, settings));
};
export const formatPhase = (v, settings) => (v === null || v === undefined || !Number.isFinite(v) ? "—" : plainFormat(v, phaseUnit(settings)));
// A reference impedance: a positive number with an optional SI prefix (50, 600, 1k, 1.5meg), else null.
export function parseOhms(text) {
  const match = /^\s*(\d+(?:\.\d*)?|\.\d+)(?:e([+-]?\d+))?\s*(meg|[kKmMgG])?\s*(?:Ω|ohms?)?\s*$/i.exec(String(text));
  if (!match) return null;
  const scale = { k: 1e3, m: 1e-3, M: 1e6, meg: 1e6, g: 1e9, G: 1e9 };
  const suffix = match[3] ? (match[3].toLowerCase() === "meg" ? "meg" : match[3]) : "";
  const value = Number(match[1]) * 10 ** Number(match[2] || 0) * (suffix ? scale[suffix] : 1);
  return value > 0 && Number.isFinite(value) ? value : null;
}
// Stored AC settings with only the fields that can be read.
function readAc(value) {
  if (!value || typeof value !== "object") return null;
  const ac = {};
  if (AC_MAGS.includes(value.mag)) ac.mag = value.mag;
  if (typeof value.r === "number" && value.r > 0 && Number.isFinite(value.r)) ac.r = value.r;
  if (AC_PHASES.includes(value.phase)) ac.phase = value.phase;
  if (AC_SCALES.includes(value.xscale)) ac.xscale = value.xscale;
  return Object.keys(ac).length ? ac : null;
}

// A stored trace, or null when it cannot be read.
function readTrace(trace) {
  if (!trace || !isText(trace.probe)) return null;
  const read = { probe: trace.probe, kind: trace.kind === "current" ? "current" : "voltage", hidden: trace.hidden === true };
  if (trace.showMag === false) read.showMag = false;
  if (trace.showPhase === false) read.showPhase = false;
  return read;
}

// A tile in its stored form, or null when it cannot be read. A single-probe tile becomes a tile
// with that probe as its only trace; traces that cannot be read, or repeat an earlier one, are
// dropped, and a `selected` key that is not among the traces is reset to the first.
function readTile(tile) {
  if (!tile || !isText(tile.id) || !isText(tile.study)) return null;
  if (tile.kind === "values") return { id: tile.id, kind: "values", study: tile.study };
  if (tile.kind !== "waveform" || !isText(tile.group)) return null;
  let stored = [];
  if (Array.isArray(tile.traces)) stored = tile.traces;
  else if (isText(tile.probe)) stored = [{ probe: tile.probe, kind: tile.probeKind, hidden: false }];
  const traces = [];
  for (const value of stored) {
    const trace = readTrace(value);
    if (trace && !traces.some((t) => sameTrace(t, trace.probe, trace.kind))) traces.push(trace);
  }
  if (!traces.length) return null;
  const selected = traces.some((t) => traceKey(t) === tile.selected) ? tile.selected : traceKey(traces[0]);
  const read = { id: tile.id, kind: "waveform", study: tile.study, group: tile.group, traces, selected };
  if (tile.grid === false) read.grid = false;
  if (tile.tracesPanel === true) read.tracesPanel = true;
  const ac = readAc(tile.ac);
  if (ac) read.ac = ac;
  const sweep = readSweepView(tile.sweep);
  if (sweep) read.sweep = sweep;
  return read;
}

// Stored tiles and their weights as an area's lists: tiles that cannot be read are dropped, and
// weights that do not match the tiles are reset to equal.
function readTiles(stored, storedSizes) {
  const kept = [];
  stored.forEach((value, i) => {
    const tile = readTile(value);
    if (tile) kept.push({ tile, size: Array.isArray(storedSizes) ? storedSizes[i] : undefined });
  });
  const sizesOk = kept.every(({ size }) => goodWeight(size));
  return { tiles: kept.map(({ tile }) => tile), sizes: kept.map(({ size }) => (sizesOk ? size : 1)) };
}

class Malformed extends Error {}

// A stored node, read strictly: anything but unreadable tiles (dropped) and mismatched weights
// (reset) makes the whole layout unreadable.
function readNode(node, ids) {
  if (!node || typeof node !== "object") throw new Malformed();
  if (node.type === "area") {
    if (!isText(node.id) || ids.has(node.id) || !Array.isArray(node.tiles)) throw new Malformed();
    ids.add(node.id);
    const { tiles, sizes } = readTiles(node.tiles, node.sizes);
    for (const tile of tiles) { if (ids.has(tile.id)) throw new Malformed(); ids.add(tile.id); }
    return { type: "area", id: node.id, tiles, sizes };
  }
  if (node.type !== "split" || (node.dir !== "row" && node.dir !== "column") || !Array.isArray(node.children) || !node.children.length) throw new Malformed();
  const children = node.children.map((child) => readNode(child, ids));
  const sizesOk = Array.isArray(node.sizes) && node.sizes.length === children.length && node.sizes.every(goodWeight);
  return { type: "split", dir: node.dir, children, sizes: sizesOk ? [...node.sizes] : children.map(() => 1) };
}

const cloneTree = (root) => JSON.parse(JSON.stringify(root));

// Keep only the tiles for which keep(tile) holds, with their weights (in place; normalise after).
function keepTiles(root, keep) {
  for (const area of allAreas(root)) {
    const kept = area.tiles.map((tile, i) => [tile, area.sizes[i]]).filter(([tile]) => keep(tile));
    area.tiles = kept.map(([tile]) => tile);
    area.sizes = kept.map(([, size]) => size);
  }
}

// Give each x-group to one study: going through the trees in `order`, a group's first study keeps
// its id and each other study's tiles in it move to a new group of their own (one per study).
function splitGroups(trees, order) {
  const owner = new Map();
  const moved = new Map();
  for (const study of order) {
    for (const tile of allTiles(trees[study])) {
      if (tile.kind !== "waveform") continue;
      if (!owner.has(tile.group)) owner.set(tile.group, study);
      if (owner.get(tile.group) === study) continue;
      const key = `${study}\u0000${tile.group}`;
      if (!moved.has(key)) moved.set(key, newId());
      tile.group = moved.get(key);
    }
  }
}

// Version 2's shared tree as one tree per study, in config order: each keeps that study's tiles in
// their arrangement, areas left empty are removed, and an area kept in several trees gets a new id
// in all but the first. Tiles of studies not in the config are dropped.
function splitShared(root, studies) {
  const trees = {};
  const areaIds = new Set();
  for (const { id } of studies) {
    const tree = root ? cloneTree(root) : null;
    keepTiles(tree, (tile) => tile.study === id);
    trees[id] = normalise(tree);
    for (const area of allAreas(trees[id])) {
      if (areaIds.has(area.id)) area.id = newId();
      areaIds.add(area.id);
    }
  }
  splitGroups(trees, studies.map((s) => s.id));
  return trees;
}

// A stored version 2 tree (or version 1 column), read as version 2 did; null when it is empty, and
// Malformed when it cannot be read or exceeds the cap.
function readShared(value) {
  if (value.version === 1) {
    const root = value.root;
    if (!root || root.type !== "column" || !Array.isArray(root.children)) throw new Malformed();
    const { tiles, sizes } = readTiles(root.children, root.sizes);
    return normalise(newArea(tiles, sizes));
  }
  if (value.root === null) return null;
  const root = normalise(readNode(value.root, new Set()));
  if (!withinCap(root)) throw new Malformed();
  return root;
}

// A stored pane tree, read strictly as readNode reads a tab's tree: a pane needs a unique id and a
// list of tabs; tabs that are not ids are dropped, and an active tab that is not an id reads as null.
function readPanes(node, ids) {
  if (!node || typeof node !== "object") throw new Malformed();
  if (node.type === "pane") {
    if (!isText(node.id) || ids.has(node.id) || !Array.isArray(node.tabs)) throw new Malformed();
    ids.add(node.id);
    return { type: "pane", id: node.id, tabs: node.tabs.filter(isText), active: isText(node.active) ? node.active : null };
  }
  if (node.type !== "split" || (node.dir !== "row" && node.dir !== "column") || !Array.isArray(node.children) || !node.children.length) throw new Malformed();
  const children = node.children.map((child) => readPanes(child, ids));
  const sizesOk = Array.isArray(node.sizes) && node.sizes.length === children.length && node.sizes.every(goodWeight);
  return { type: "split", dir: node.dir, children, sizes: sizesOk ? [...node.sizes] : children.map(() => 1) };
}

// A stored layout's trees, read for version 3 and 4 alike. A tree that exceeds the cap becomes an
// empty tab, and tiles kept under another study's tree are dropped. `order` (the tabs, pane by
// pane) decides which study keeps a shared x-group's id.
function readTrees(stored, order) {
  if (!stored || typeof stored !== "object") throw new Malformed();
  const ids = new Set();
  const trees = {};
  for (const [study, node] of Object.entries(stored)) {
    if (node === null) { trees[study] = null; continue; }
    const tree = readNode(node, ids);
    keepTiles(tree, (tile) => tile.study === study);
    const root = normalise(tree);
    trees[study] = withinCap(root) ? root : null;
  }
  splitGroups(trees, [...order, ...Object.keys(trees).filter((id) => !order.includes(id))]);
  return trees;
}

// A stored version 3 or 4 layout's panes, active pane and trees. Version 3's single pane becomes
// the root of the pane tree, and the active pane. A version 4 pane tree that exceeds the cap
// becomes a single pane holding its tabs in tree order, with the active pane's active tab.
function readTabs(value) {
  let panes;
  let activePane;
  if (value.version === 3) {
    const pane = value.panes;
    if (!pane || pane.type !== "pane" || !Array.isArray(pane.tabs)) throw new Malformed();
    panes = { type: "pane", id: isText(pane.id) ? pane.id : newId(), tabs: pane.tabs.filter(isText), active: isText(pane.active) ? pane.active : null };
    activePane = panes.id;
  } else {
    panes = normalise(readPanes(value.panes, new Set()), () => false);
    activePane = isText(value.activePane) ? value.activePane : null;
    if (!withinCap(panes)) {
      const all = allPanes(panes);
      const active = all.find((pane) => pane.id === activePane) || all[0];
      panes = newPane(all.flatMap((pane) => pane.tabs), active.active);
      activePane = panes.id;
    }
  }
  const trees = readTrees(value.trees, allPanes(panes).flatMap((pane) => pane.tabs));
  return { panes, activePane, trees };
}

// A stored layout, reconciled with the config's studies (see syncTabs); a single pane of empty
// tabs when it is missing, from an unknown version, or malformed. Versions 1 and 2 become one tab
// per study in config order (see splitShared); version 3 becomes a single pane. A pane's active
// tab whose study is not in the config is replaced by that pane's first tab.
export function parseLayout(value, studies = []) {
  let layout = emptyLayout();
  if (value && typeof value === "object") {
    try {
      if (value.version === 1 || value.version === 2) layout.trees = splitShared(readShared(value), studies);
      else if (value.version === 3 || value.version === LAYOUT_VERSION) layout = { ...layout, ...readTabs(value) };
    } catch (error) {
      if (!(error instanceof Malformed)) throw error;
    }
  }
  for (const pane of allPanes(layout.panes)) if (!studies.some((s) => s.id === pane.active)) pane.active = null;
  return syncTabs(layout, studies);
}

// The values tile for a study (op results) in a tree.
export const findTile = (root, study) => allTiles(root).find((tile) => tile.kind === "values" && tile.study === study);
export const hasWaveformTiles = (root, study) => allTiles(root).some((tile) => tile.kind === "waveform" && tile.study === study);
// The first waveform tile of the study that shows the probe as a trace.
export const findWaveformTile = (root, study, probe, probeKind = "voltage") => allTiles(root).find(
  (tile) => tile.kind === "waveform" && tile.study === study && tileHasTrace(tile, probe, probeKind));

// Append tiles at the end of the tree's bottom-right area, each with an average share of its
// height, and return the new root; on an empty tree the tiles start a single area.
export function appendTiles(root, tiles) {
  const tree = root || newArea();
  const area = bottomRight(tree);
  for (const tile of tiles) {
    area.sizes.push(mean(area.sizes));
    area.tiles.push(tile);
  }
  return tree;
}

// Empties a study's tab (it stays in place), e.g. after its type changed.
export function clearTab(layout, study) {
  if (study in layout.trees) layout.trees[study] = null;
  return layout;
}

// Where a study's tab sits: `{ paneId, index }` in its pane's strip, or null when it has no tab.
export function tabPlacement(layout, study) {
  const pane = paneOf(layout, study);
  return pane ? { paneId: pane.id, index: pane.tabs.indexOf(study) } : null;
}

// Brings a study's tab back (in place), e.g. when an undo restores a deleted study: its tree is set to
// `tree`, and its tab is put at `placement` (see tabPlacement), else at the end of the active pane's
// strip when that pane is gone. A study that already has a tab keeps it.
export function restoreTab(layout, study, placement, tree) {
  layout.trees[study] = tree || null;
  if (paneOf(layout, study)) return layout;
  const home = placement && findPane(layout, placement.paneId);
  const pane = home || activePaneOf(layout);
  if (!pane) return layout;
  const at = home ? Math.min(Math.max(0, placement.index), pane.tabs.length) : pane.tabs.length;
  pane.tabs = [...pane.tabs.slice(0, at), study, ...pane.tabs.slice(at)];
  return layout;
}

// Add a tile of `study` at the end of its tab's bottom-right area.
export function addTile(layout, study, kind = "values", fields = {}) {
  const tile = { id: newId(), kind, study, ...fields };
  layout.trees[study] = appendTiles(layout.trees[study], [tile]);
  return tile;
}

// One waveform tile per probe ({ probe, kind }), in order, each with that probe as its only trace,
// all in one new x-group, at the end of the study's tab's bottom-right area.
export function addWaveformTiles(layout, study, items) {
  const group = newId();
  const tiles = items.map(({ probe, kind }) => ({ id: newId(), kind: "waveform", study, group, traces: [newTrace(probe, kind)], selected: traceKey({ probe, kind }) }));
  if (tiles.length) layout.trees[study] = appendTiles(layout.trees[study], tiles);
  return tiles;
}

// Append a shown trace to a waveform tile, unless it already has it; the selection is kept.
export function addTrace(tile, probe, kind) {
  if (tileHasTrace(tile, probe, kind)) return false;
  tile.traces.push(newTrace(probe, kind));
  return true;
}

// Remove trace `index` of a waveform tile. When it was selected, the next trace is selected, or
// the previous one when it was last. Returns false when the tile has no trace left (close it).
export function removeTrace(tile, index) {
  const [gone] = tile.traces.splice(index, 1);
  if (!tile.traces.length) return false;
  if (gone && traceKey(gone) === tile.selected) tile.selected = traceKey(tile.traces[Math.min(index, tile.traces.length - 1)]);
  return true;
}

// The study's probes ({ probe, kind }, voltages first) that the tile does not show yet.
export const missingTraces = (tile, items) => items.filter(({ probe, kind }) => !tileHasTrace(tile, probe, kind));

// The traces list of a waveform tile: `{ key, label, checked, disabled }` for each probe it can hold,
// the tile's traces first (in trace order, checked), then the study's other probes (voltages, then
// currents, in the study's order). An AC tile lists only probes of its traces' kind. `filter`
// keeps entries whose label contains it, ignoring case. A tile's only trace is disabled, so the list
// never empties it. Given `order` (keys, as a list showed them before), entries keep that order and
// keys not in it follow in the usual order, so toggling an entry does not move it.
export function traceChoices(tile, study, filter = "", order = null) {
  const kind = isAcStudy(study) && tile.traces.length ? tile.traces[0].kind : null;
  const entry = (probe, kindOf, checked) => ({ key: traceKey({ probe, kind: kindOf }), label: probeLabel(probe, kindOf), checked,
    disabled: checked && tile.traces.length === 1 });
  let entries = [
    ...tile.traces.map((t) => entry(t.probe, t.kind, true)),
    ...(study ? missingTraces(tile, probeItems(study)) : []).filter((item) => !kind || item.kind === kind).map((item) => entry(item.probe, item.kind, false)),
  ];
  const needle = String(filter || "").trim().toLowerCase();
  if (needle) entries = entries.filter((e) => e.label.toLowerCase().includes(needle));
  if (order) {
    const at = new Map(order.map((key, i) => [key, i]));
    entries = entries.map((e, i) => [at.has(e.key) ? at.get(e.key) : order.length + i, e]).sort((a, b) => a[0] - b[0]).map(([, e]) => e);
  }
  return entries;
}

// Add or remove the trace `key` ("<kind>:<probe>") of a waveform tile: an absent one is added at the
// end, shown, without changing the selection; a present one is removed as its chip's remove button
// does. Returns "added", "removed", or false when nothing changed (the key cannot be read, or it is
// the tile's only trace, which the list never removes).
export function toggleTraceKey(tile, key) {
  const [kind, probe] = String(key).split(/:(.*)/s);
  if (!probe || !PROBE_KINDS.includes(kind)) return false;
  const index = tile.traces.findIndex((t) => sameTrace(t, probe, kind));
  if (index < 0) return addTrace(tile, probe, kind) ? "added" : false;
  if (tile.traces.length === 1) return false;
  removeTrace(tile, index);
  return "removed";
}

// Move a tile into x-group `group`, or into a new group of its own when `group` is null.
export function setTileGroup(tile, group) { tile.group = group || newId(); }

// A tab's group labels: "X1", "X2", ... numbered by where each group first appears in its tree, area by area.
export function groupLabels(root) {
  const labels = {};
  for (const tile of allTiles(root)) {
    if (tile.kind === "waveform" && !(tile.group in labels)) labels[tile.group] = `X${Object.keys(labels).length + 1}`;
  }
  return labels;
}

// Remove the tile at `index` of `area` and return the tree's new root; an area left empty is removed with it.
export function closeTile(root, area, index) {
  area.tiles.splice(index, 1);
  area.sizes.splice(index, 1);
  return normalise(root);
}

// Move a tile up (delta -1) or down (+1) within its area; its height weight moves with it.
export function moveTile(area, index, delta) {
  const { tiles, sizes } = area;
  const to = index + delta;
  if (to < 0 || to >= tiles.length) return;
  [tiles[index], tiles[to]] = [tiles[to], tiles[index]];
  [sizes[index], sizes[to]] = [sizes[to], sizes[index]];
}

// Move `delta` weight from part index+1 to part index of a weights array (a split's children or an
// area's tiles; negative moves it back), keeping both at least `minWeight` and their sum unchanged.
export function resizeNeighbours(sizes, index, delta, minWeight, start) {
  const [a, b] = start || [sizes[index], sizes[index + 1]];
  const total = a + b;
  const next = Math.min(Math.max(a + delta, minWeight), total - minWeight);
  sizes[index] = next;
  sizes[index + 1] = total - next;
}

// Dropping a dragged tile. A place is one of
//   { kind: "insert", area, index }   insert into area `area` (an id) before its tile `index` (counted
//                                     before the dragged tile is taken out), or after its last tile;
//   { kind: "side", area, side }      split area `area` and put the tile in a new area on its "left" or "right";
//   { kind: "edge", side }            a new area along the tab's "left", "right", "top" or "bottom" edge.

// Take tile `tileId` out of its area (the area may be left empty until the tree is normalised).
function takeTile(root, tileId) {
  const area = areaOf(root, tileId);
  if (!area) return null;
  const index = area.tiles.findIndex((tile) => tile.id === tileId);
  area.sizes.splice(index, 1);
  return { tile: area.tiles.splice(index, 1)[0], from: area.id, index };
}

// Move tile `tileId` to `place` in the tree `root` (changed in place) and return the new root, or
// null when the place no longer exists once the tile is taken out (its area held only that tile).
export function applyDrop(root, tileId, place) {
  const taken = takeTile(root, tileId);
  if (!taken) return null;
  const { tile } = taken;
  root = normalise(root);
  if (place.kind === "insert") {
    const area = findArea(root, place.area);
    if (!area) return null;
    const index = taken.from === place.area && taken.index < place.index ? place.index - 1 : place.index;
    area.sizes.splice(index, 0, mean(area.sizes));
    area.tiles.splice(index, 0, tile);
    return normalise(root);
  }
  const fresh = newArea([tile]);
  if (place.kind === "side") {
    const area = findArea(root, place.area);
    if (!area) return null;
    const parent = parentOf(root, area);
    if (parent && parent.dir === "row") {
      // The new area joins the row with an equal share.
      const at = parent.children.indexOf(area) + (place.side === "right" ? 1 : 0);
      parent.sizes.splice(at, 0, mean(parent.sizes));
      parent.children.splice(at, 0, fresh);
      return normalise(root);
    }
    // The area becomes a row of two equal parts in the slot it had.
    const split = { type: "split", dir: "row", children: place.side === "right" ? [area, fresh] : [fresh, area], sizes: [1, 1] };
    if (!parent) return normalise(split);
    parent.children.splice(parent.children.indexOf(area), 1, split);
    return normalise(root);
  }
  const dir = place.side === "left" || place.side === "right" ? "row" : "column";
  const first = place.side === "left" || place.side === "top";
  if (!root) return fresh;
  if (root.type === "split" && root.dir === dir) {
    const at = first ? 0 : root.children.length;
    root.sizes.splice(at, 0, mean(root.sizes));
    root.children.splice(at, 0, fresh);
    return normalise(root);
  }
  return normalise({ type: "split", dir, children: first ? [fresh, root] : [root, fresh], sizes: [1, 1] });
}

// Every place a drag of tile `tileId` lists, in order: insertion points, the sides of each area,
// then the tab's edges (its top and bottom only while the root is a row). Each candidate is
// simulated on a copy of the tree; `offer` is the place to use when the pointer is over this
// candidate: itself when its result is within the cap, changes the layout and is the first with
// that result; an earlier candidate with the same result; or null.
export function dropCandidates(root, tileId) {
  const current = shapeKey(root);
  const areas = allAreas(root);
  const places = [];
  for (const area of areas) for (let index = 0; index <= area.tiles.length; index += 1) places.push({ kind: "insert", area: area.id, index });
  for (const area of areas) for (const side of ["left", "right"]) places.push({ kind: "side", area: area.id, side });
  const edges = root && root.type === "split" && root.dir === "row" ? ["left", "right", "top", "bottom"] : ["left", "right"];
  for (const side of edges) places.push({ kind: "edge", side });
  const kept = new Map();
  return places.map((place) => {
    const result = applyDrop(cloneTree(root), tileId, place);
    const key = result ? shapeKey(result) : current;
    let offer = null;
    if (result && key !== current && withinCap(result)) {
      if (!kept.has(key)) kept.set(key, place);
      offer = kept.get(key);
    }
    return { place, key, offer };
  });
}

// The candidates that are offered as themselves.
export const offeredPlaces = (root, tileId) => dropCandidates(root, tileId).filter((c) => c.offer === c.place).map((c) => c.place);

// Dropping a dragged tab. A place is one of
//   { kind: "strip", pane, index }  insert into pane `pane`'s (an id) tabs before its tab `index`
//                                   (counted before the dragged tab is taken out), or after its last;
//   { kind: "body", pane }          append to pane `pane`'s tabs;
//   { kind: "split", pane, side }   split pane `pane` and put the tab in a new pane on its "left",
//                                   "right", "top" or "bottom";
//   { kind: "edge", side }          a new pane along the workspace's "left", "right", "top" or
//                                   "bottom" edge, spanning it.

// Put `fresh` beside `node` on `side` in the tree `root` (changed in place) and return the new
// root: it joins `node`'s parent with an equal share when that split runs the same way, else `node`
// becomes a split of two equal parts in the slot it had. Without a node, beside the whole root.
function besideNode(root, node, fresh, side) {
  const dir = side === "left" || side === "right" ? "row" : "column";
  const first = side === "left" || side === "top";
  const parent = node ? parentOf(root, node) : null;
  const target = node || root;
  const holder = node ? parent : root.type === "split" ? root : null;
  if (holder && holder.dir === dir) {
    const at = node ? holder.children.indexOf(node) + (first ? 0 : 1) : first ? 0 : holder.children.length;
    holder.sizes.splice(at, 0, mean(holder.sizes));
    holder.children.splice(at, 0, fresh);
    return root;
  }
  const split = { type: "split", dir, children: first ? [fresh, target] : [target, fresh], sizes: [1, 1] };
  if (!parent) return split;
  parent.children.splice(parent.children.indexOf(target), 1, split);
  return root;
}

// Move tab `tabId` to `place` and return a new layout (its pane tree a copy, its trees shared),
// normalised, with the tab active in the pane it lands in and that pane active; null when the tab
// or the place's pane does not exist. The pane the tab leaves activates the tab at the same place,
// else its last, and is removed when it is left empty.
export function applyTabDrop(layout, tabId, place) {
  const panes = cloneTree(layout.panes);
  const next = { ...layout, panes };
  const source = paneOf(next, tabId);
  if (!source) return null;
  const from = source.tabs.indexOf(tabId);
  source.tabs.splice(from, 1);
  if (source.active === tabId) source.active = source.tabs.length ? source.tabs[Math.min(from, source.tabs.length - 1)] : null;
  let target;
  if (place.kind === "strip" || place.kind === "body") {
    target = findPane(next, place.pane);
    if (!target) return null;
    let index = place.kind === "body" ? target.tabs.length : Math.min(place.index, target.tabs.length + (target === source ? 1 : 0));
    if (target === source && place.kind === "strip" && from < index) index -= 1;
    target.tabs.splice(index, 0, tabId);
  } else {
    let node = null;
    if (place.kind === "split") {
      node = findPane(next, place.pane);
      if (!node) return null;
    }
    target = newPane([tabId]);
    next.panes = besideNode(panes, node, target, place.side);
  }
  target.active = tabId;
  next.panes = normalisePanes(next.panes);
  next.activePane = target.id;
  return next;
}

// Every place a drag of tab `tabId` lists, in order: each pane's strip positions, the workspace's
// edges, each pane's edges, then each pane's body other than the tab's own. Each candidate is
// simulated on a copy of the panes; `offer` is the place to use when the pointer is over this
// candidate: itself when its result is within the cap, changes the panes and is the first with that
// result; an earlier candidate with the same result; or null. Unlike areas, a pane's top and
// bottom edges are listed, since a pane does not stack its tabs.
export function tabDropCandidates(layout, tabId) {
  const current = paneShapeKey(layout.panes);
  const panes = allPanes(layout.panes);
  const own = paneOf(layout, tabId);
  const sides = ["left", "right", "top", "bottom"];
  const places = [];
  for (const pane of panes) for (let index = 0; index <= pane.tabs.length; index += 1) places.push({ kind: "strip", pane: pane.id, index });
  for (const side of sides) places.push({ kind: "edge", side });
  for (const pane of panes) for (const side of sides) places.push({ kind: "split", pane: pane.id, side });
  for (const pane of panes) if (pane !== own) places.push({ kind: "body", pane: pane.id });
  const kept = new Map();
  return places.map((place) => {
    const result = applyTabDrop(layout, tabId, place);
    const key = result ? paneShapeKey(result.panes) : current;
    let offer = null;
    if (result && key !== current && withinCap(result.panes)) {
      if (!kept.has(key)) kept.set(key, place);
      offer = kept.get(key);
    }
    return { place, key, offer };
  });
}

// The tab drop candidates that are offered as themselves.
export const offeredTabPlaces = (layout, tabId) => tabDropCandidates(layout, tabId).filter((c) => c.offer === c.place).map((c) => c.place);

// A probe name made safe for a file name, as the CLI does for its CSV files.
export const sanitizeName = (name) => String(name).replace(/[^A-Za-z0-9._-]/g, "_");
// Lower-case name with each run of other characters as one "-", trimmed; the id if nothing is left.
// Keep in step with kebab_name in src/spiceanalyst/cli.py.
export const kebabName = (name, fallback) => String(name).toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "") || sanitizeName(fallback);
// <kebab-name>_<type>_<probe>.<ext>, the CLI's CSV name without its clash suffix. `probe` may be a
// list of probe labels, which are joined with "_".
export const exportName = (study, probe, ext) => {
  const probes = Array.isArray(probe) ? probe : [probe];
  return `${kebabName(study.name || "", study.id)}_${study.type}_${probes.map(sanitizeName).join("_")}.${ext}`;
};

function download(blob, name) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

// X cursors start at one third and two thirds of the visible range; on a log axis, by ratio.
export const thirds = ([min, max]) => [min + (max - min) / 3, min + (2 * (max - min)) / 3];
export const logThirds = ([min, max]) => thirds([Math.log10(min), Math.log10(max)]).map((v) => 10 ** v);

// The summary entry for a probe of a kind in a tran run result (probe names are case-insensitive).
const runProbe = (result, probe, kind) => {
  const byName = result && result.status === "ok" && result.probes ? result.probes[kind] : null;
  if (!byName) return null;
  const key = Object.keys(byName).find((name) => sameName(name, probe));
  return key === undefined ? null : key;
};
// A run's x span: its times, or its frequencies for an AC run.
const runSpan = (result) => (result.type === "ac" ? [result.f0, result.f1] : [result.t0, result.t1]);
// An op sweep plot's x span with a little room either side, so the end markers are not on the
// edges: by ratio on a log axis, half a step on an ordinal one; around a lone value, a span of its own.
// How close (CSS pixels) a dragged X cursor must come to a point to snap onto it.
export const SNAP_PX = 6;
// x moved onto the nearest of xs whose value is a number (every x when values is null), when that
// one is within SNAP_PX pixels by toPx; otherwise x unchanged.
export function snapToPoint(x, xs, values, toPx) {
  const at = toPx(x);
  if (!Number.isFinite(at)) return x;
  let best = x;
  let gap = Infinity;
  xs.forEach((v, i) => {
    if (!Number.isFinite(v) || (values && !Number.isFinite(values[i]))) return;
    const d = Math.abs(toPx(v) - at);
    if (d <= SNAP_PX && d < gap) { gap = d; best = v; }
  });
  return best;
}

const sameRange = (a, b) => Boolean(a && b) && a[0] === b[0] && a[1] === b[1];

export function xySpan(xy) {
  const xs = xy.x.filter(Number.isFinite);
  if (!xs.length) return xy.scale === "log" ? [1, 10] : [0, 1];
  const [lo, hi] = [Math.min(...xs), Math.max(...xs)];
  if (xy.scale === "ordinal") return [lo - 0.25, hi + 0.25];
  if (xy.scale === "log") {
    const [a, b] = [Math.log10(lo), Math.log10(hi)];
    const pad = b > a ? (b - a) * 0.04 : 0.5;
    return [10 ** (a - pad), 10 ** (b + pad)];
  }
  const pad = hi > lo ? (hi - lo) * 0.04 : Math.abs(lo) * 0.1 || 1;
  return [lo - pad, hi + pad];
}
const traceLabel = (trace) => probeLabel(trace.probe, trace.kind);
// A waveform tile's name in labels: its traces' probes, in order.
export const tileLabel = (tile) => tile.traces.map(traceLabel).join(", ");
// A tile's title as the workspace shows it: its study's name (a removed study has none).
export const tileTitleOf = (tile, study) => (study ? study.name || "Untitled" : "a removed study");
// A tile's name in control labels: its traces for a waveform tile, its study's name for a values tile.
export const tileNameOf = (tile, study) => (tile.kind === "waveform" ? tileLabel(tile) : tileTitleOf(tile, study));

// A button that opens a list of choices beside it. items: [[value, label, opts?], ...]; `selected`,
// when given, marks the current value. opts: { checked (a check box item when given), disabled,
// sep (a divider above the item) }. The list is fixed-positioned (tiles clip their overflow), opens
// to the right of the button, flips upward where it would pass the bottom of the workspace and
// leftward where it would pass the window's right edge.
// Arrow keys move, Home and End jump, Escape or a click outside closes.
// Where a fixed-position popup (a menu list) opens beside its trigger: to the trigger's right, or to
// its left when it would pass the window's right edge (a pane strip's split menu); level with the
// trigger's top, or ending at its bottom when it would pass the bottom of the workspace (or window).
function placePopup(trigger, popup) {
  const at = trigger.getBoundingClientRect();
  const room = trigger.closest(".workspace");
  const bottom = Math.min(room ? room.getBoundingClientRect().bottom : window.innerHeight, window.innerHeight);
  const height = popup.offsetHeight;
  const top = at.top + height > bottom ? Math.max(0, at.bottom - height) : at.top;
  const width = popup.offsetWidth;
  const left = at.right + 2 + width > window.innerWidth ? Math.max(0, at.left - 2 - width) : at.right + 2;
  return { left, top };
}

const Menu = {
  components: { Icon },
  props: { icon: String, text: String, items: Array, selected: String, title: String, label: String, disabled: Boolean },
  emits: ["select"],
  data() { return { open: false, pos: { left: 0, top: 0 } }; },
  beforeUnmount() { this.detach(); },
  methods: {
    outside(event) { if (!this.$el.contains(event.target)) this.close(false); },
    attach() { document.addEventListener("pointerdown", this.outside, true); window.addEventListener("resize", this.close); },
    detach() { document.removeEventListener("pointerdown", this.outside, true); window.removeEventListener("resize", this.close); },
    async show() {
      this.open = true;
      this.attach();
      await nextTick();
      const list = this.$refs.list;
      if (!list) return;
      this.pos = placePopup(this.$refs.trigger, list);
      const entries = this.entries();
      this.focusItem(Math.max(0, entries.findIndex((el) => el.classList.contains("current"))));
    },
    close(refocus = true) {
      if (!this.open) return;
      this.open = false;
      this.detach();
      if (refocus === true && this.$refs.trigger) this.$refs.trigger.focus();
    },
    toggle() { if (this.open) this.close(); else this.show(); },
    // The items that can take focus (disabled ones are skipped by the arrow keys).
    entries() { return Array.from(this.$refs.list ? this.$refs.list.querySelectorAll("[role^=menuitem]:not(:disabled)") : []); },
    role(opts) { return opts && opts.checked !== undefined ? "menuitemcheckbox" : this.selected === undefined ? "menuitem" : "menuitemradio"; },
    checked(value, opts) {
      if (opts && opts.checked !== undefined) return String(Boolean(opts.checked));
      return this.selected === undefined ? undefined : String(value === this.selected);
    },
    focusItem(index) {
      const entries = this.entries();
      if (!entries.length) return;
      entries[Math.min(Math.max(index, 0), entries.length - 1)].focus();
    },
    onTriggerKey(event) {
      if (event.key === "ArrowDown" || event.key === "ArrowUp") { event.preventDefault(); if (!this.open) this.show(); }
    },
    onKey(event) {
      const entries = this.entries();
      const at = entries.indexOf(document.activeElement);
      const go = (i) => { event.preventDefault(); this.focusItem((i + entries.length) % entries.length); };
      if (event.key === "ArrowDown") go(at + 1);
      else if (event.key === "ArrowUp") go(at - 1);
      else if (event.key === "Home") { event.preventDefault(); this.focusItem(0); }
      else if (event.key === "End") { event.preventDefault(); this.focusItem(entries.length - 1); }
      else if (event.key === "Escape") { event.preventDefault(); event.stopPropagation(); this.close(); }
      else if (event.key === "Tab") this.close(false);
    },
    pick(value) { this.close(); this.$emit("select", value); },
  },
  template: `
    <span class="menu">
      <button type="button" ref="trigger" class="menu-trigger" :class="{ badge: !icon }" :disabled="disabled" :title="title" :aria-label="label"
              aria-haspopup="menu" :aria-expanded="open" @click="toggle" @keydown="onTriggerKey">
        <Icon v-if="icon" :name="icon"/><template v-else>{{ text }}</template>
      </button>
      <ul v-if="open" ref="list" class="menu-list" role="menu" :aria-label="label" :style="{ left: pos.left + 'px', top: pos.top + 'px' }" @keydown="onKey">
        <li v-for="[value, name, opts] in items" :key="value" role="none" :class="{ sep: opts && opts.sep }">
          <button type="button" tabindex="-1" :role="role(opts)" :aria-checked="checked(value, opts)" :disabled="Boolean(opts && opts.disabled)"
                  :class="{ current: value === selected, checked: opts && opts.checked }" @click="pick(value)">{{ name }}</button>
        </li>
      </ul>
    </span>`,
};

// A waveform tile's traces list (see traceChoices): a filter field over a checklist of the study's
// probes, the tile's traces first. Toggling an entry adds or removes the trace through the page's actions; the entries keep the
// order they had when the list was shown or the filter last changed, so an entry does not move when
// it is toggled. In a menu (mode "menu") the entries are menu checkboxes reached with the arrow keys
// from the field; in the panel (mode "panel") they are checkboxes in the tab order. The `head` slot
// is placed after the field.
const TraceList = {
  inject: ["act"],
  props: { tile: Object, study: Object, label: String, mode: { type: String, default: "menu" }, autofocus: Boolean },
  data() { return { filter: "", order: null, before: new Set() }; },
  computed: {
    entries() { return traceChoices(this.tile, this.study, this.filter, this.order); },
    menu() { return this.mode === "menu"; },
  },
  watch: { filter() { this.snapshot(); } },
  created() { this.snapshot(); },
  mounted() { if (this.autofocus) this.$refs.filter.focus(); },
  methods: {
    // Take the current order (checked first) as the order to keep.
    snapshot() {
      const fresh = traceChoices(this.tile, this.study, this.filter);
      this.order = fresh.map((e) => e.key);
      this.before = new Set(fresh.filter((e) => e.checked).map((e) => e.key));
    },
    // The probe and kind an entry's key ("<kind>:<probe>") names, as the trace actions take them.
    traceArgs(key) { const [kind, probe] = String(key).split(/:(.*)/s); return { probe, kind }; },
    // A separator between the entries that were checked when the order was taken and the others.
    sep(i) { return i > 0 && this.before.has(this.entries[i - 1].key) && !this.before.has(this.entries[i].key); },
    buttons() { return Array.from(this.$refs.list ? this.$refs.list.querySelectorAll("button:not(:disabled)") : []); },
    focusAt(i) {
      const all = this.buttons();
      if (!all.length) return;
      all[Math.min(Math.max(i, 0), all.length - 1)].focus();
    },
    onFilterKey(event) {
      if (event.key === "ArrowDown") { event.preventDefault(); this.focusAt(0); }
      else if (event.key === "Enter") {
        event.preventDefault();
        const first = this.entries.find((e) => !e.disabled);
        if (first) this.act(first.checked ? "remove_trace" : "add_trace", this.tile.id, this.traceArgs(first.key));
      }
    },
    onListKey(event) {
      const all = this.buttons();
      const at = all.indexOf(document.activeElement);
      if (at < 0) return;
      if (event.key === "ArrowDown") { event.preventDefault(); this.focusAt(at + 1); }
      else if (event.key === "ArrowUp") { event.preventDefault(); if (at === 0) this.$refs.filter.focus(); else this.focusAt(at - 1); }
      else if (event.key === "Home") { event.preventDefault(); this.focusAt(0); }
      else if (event.key === "End") { event.preventDefault(); this.focusAt(all.length - 1); }
    },
  },
  template: `
    <div class="trace-list" :class="mode">
      <div class="tl-head">
        <input ref="filter" type="search" v-model="filter" placeholder="Filter" spellcheck="false" autocomplete="off"
               :aria-label="'Filter the traces of ' + label" @keydown="onFilterKey">
        <slot name="head"></slot>
      </div>
      <ul ref="list" class="tl-items" :role="menu ? 'menu' : 'group'" :aria-label="'Traces of ' + label" @keydown="onListKey">
        <li v-for="(e, i) in entries" :key="e.key" role="none" :class="{ sep: sep(i) }">
          <button type="button" :role="menu ? 'menuitemcheckbox' : 'checkbox'" :aria-checked="String(e.checked)" :tabindex="menu ? -1 : 0"
                  :class="{ checked: e.checked }" :disabled="e.disabled" :title="e.disabled ? e.label + ' is the only trace of this tile' : (e.checked ? 'Remove ' : 'Add ') + e.label"
                  data-action="add_trace remove_trace" @click="act(e.checked ? 'remove_trace' : 'add_trace', tile.id, traceArgs(e.key))">{{ e.label }}</button>
        </li>
        <li v-if="!entries.length" role="none" class="tl-empty muted">No probe matches.</li>
      </ul>
    </div>`,
};

// The Traces button of a waveform tile's side bar: opens the traces list as a menu that stays open
// while entries are toggled, with an expand button that turns it into the tile's traces panel. While
// the panel is open, the button shows as on and closes the panel. Emits expand and close-panel.
const TracesMenu = {
  components: { Icon, TraceList },
  props: { tile: Object, study: Object, label: String, panelOpen: Boolean, disabled: Boolean },
  emits: ["expand", "close-panel"],
  data() { return { open: false, pos: { left: 0, top: 0 } }; },
  beforeUnmount() { this.detach(); },
  methods: {
    outside(event) { if (!this.$el.contains(event.target)) this.close(false); },
    attach() { document.addEventListener("pointerdown", this.outside, true); window.addEventListener("resize", this.onResize); },
    detach() { document.removeEventListener("pointerdown", this.outside, true); window.removeEventListener("resize", this.onResize); },
    onResize() { this.close(false); },
    press() {
      if (this.panelOpen) this.$emit("close-panel");
      else if (this.open) this.close();
      else this.show();
    },
    async show() {
      this.open = true;
      this.attach();
      await nextTick();
      if (this.$refs.pop) this.pos = placePopup(this.$refs.trigger, this.$refs.pop);
    },
    close(refocus = true) {
      if (!this.open) return;
      this.open = false;
      this.detach();
      if (refocus && this.$refs.trigger) this.$refs.trigger.focus();
    },
    expand() { this.close(false); this.$emit("expand"); },
    onKey(event) {
      if (event.key === "Escape") { event.preventDefault(); event.stopPropagation(); this.close(); }
      else if (event.key === "Tab") {
        // Tab past the first or last control leaves the menu, closing it.
        const focusables = Array.from(this.$refs.pop.querySelectorAll("input, button:not(:disabled)"));
        const at = focusables.indexOf(document.activeElement);
        if ((event.shiftKey && at === 0) || (!event.shiftKey && at === focusables.length - 1)) this.close(false);
      }
    },
  },
  template: `
    <span class="menu">
      <button type="button" ref="trigger" class="menu-trigger toggle" :class="{ on: panelOpen }" :disabled="disabled"
              :title="panelOpen ? 'Close the traces panel' : 'Traces: the probes this tile plots'" :aria-label="(panelOpen ? 'Close traces panel of ' : 'Traces of ') + label"
              :aria-haspopup="panelOpen ? null : 'menu'" :aria-expanded="panelOpen ? null : String(open)" :aria-pressed="panelOpen ? 'true' : null" @click="press">
        <Icon name="vital_signs"/>
      </button>
      <div v-if="open" ref="pop" class="menu-list traces-pop" :style="{ left: pos.left + 'px', top: pos.top + 'px' }" @keydown="onKey">
        <TraceList :tile="tile" :study="study" :label="label" mode="menu" autofocus>
          <template #head>
            <button type="button" class="tl-icon" @click="expand" title="Open as a panel in the tile" :aria-label="'Open traces panel of ' + label"><Icon name="left_panel_open"/></button>
          </template>
        </TraceList>
      </div>
    </span>`,
};

// The most traces one /waveforms request may ask for (keep in step with the server).
const MAX_FETCH_TRACES = 16;
const GATE_STATS = [["min", "min"], ["max", "max"], ["pp", "p-p"], ["mean", "mean"], ["rms", "rms"]];

// The plot of one waveform tile. It owns the uPlot instance, its value-axis state and data
// fetching; the time range belongs to the x-group (`view.x`) and changes go through `x-range`.
// The tile's traces, their hidden flags and its selection belong to the tile; chip buttons call the page's
// actions (show/hide, remove, magnitude/phase) and select-trace and chip-down (the trace's index and
// the pointer event, for dragging a trace) are emitted. While its tab is hidden (`shown` false) it
// does not fetch: what it would have fetched is marked pending and fetched once it is shown.
const WaveformPlot = {
  components: { AngleSign, Icon },
  inject: ["act"],
  // axisWidth: { left, right }, the value-axis widths shared by the aligned tiles; the plot reports
  // its own needs through axis-width.
  // point: for a sweep study, the plotted point (e.g. "point 2: R5=3k"), shown after the study in the head label.
  // family: a family tile's view (see Workspace.familyOf), or null; the tile then plots one curve per
  // shown family value of its selected trace, and `result` is the selected curve's point.
  props: { tile: Object, study: Object, result: Object, view: Object, fitSignal: Number, ycursor: Object, axisWidth: Object, shown: { type: Boolean, default: true },
    point: { type: String, default: "" }, family: { type: Object, default: null }, pointTitle: { type: String, default: "" },
    // xy: an op sweep plot's data (see Workspace.opView), or null; the tile then plots probe values
    // against a swept axis from data it already has, and fetches and measures nothing.
    xy: { type: Object, default: null } },
  emits: ["x-range", "fit", "hover", "hot", "x-cursor", "x-release", "y-cursor", "axis-width", "select-trace", "chip-down",
    "pick-curve"],
  // dataVersion counts setData calls so readout values interpolated from the plotted data recompute.
  data() { return { failure: "", dataVersion: 0, exact: null, measureError: "", labelLeft: 0, labelRight: 0, labelTop: 0 }; },
  computed: {
    // The latest run, when it succeeded (whether or not it recorded the tile's probes).
    runDone() { return this.isOp || Boolean(this.result && this.result.status === "ok" && this.result.run_id); },
    isOp() { return Boolean(this.xy); },
    ordinal() { return Boolean(this.xy && this.xy.scale === "ordinal"); },
    // Each trace with what the plot and the chips need. colour: its palette index.
    // series: the trace's series index in the plot (an AC trace has its magnitude at series and
    // its phase at series + 1).
    traceInfo() {
      const selected = selectedTrace(this.tile);
      return this.tile.traces.map((trace, i) => ({
        i, key: traceKey(trace), probe: trace.probe, kind: trace.kind, label: traceLabel(trace), unit: UNIT[trace.kind] || "V",
        colour: i % TRACE_COLOURS, hidden: Boolean(trace.hidden), selected: trace === selected,
        present: this.isOp ? Boolean(this.xy.present[traceKey(trace)]) : this.runDone && runProbe(this.result, trace.probe, trace.kind) !== null,
        showMag: trace.showMag !== false, showPhase: trace.showPhase !== false, series: this.isAc ? 2 * i : i,
      }));
    },
    // An AC tile plots magnitude and phase against frequency, in the units of its settings.
    isAc() { return isAcStudy(this.study); },
    ac() { return this.isAc ? acSettings(this.tile, this.study) : null; },
    xLog() { return this.isOp ? this.xy.scale === "log" : Boolean(this.ac && this.ac.xscale === "log"); },
    xUnit() { return this.isOp ? "" : this.isAc ? "Hz" : "s"; },
    // An AC tile's traces are all of one kind, its first trace's.
    acKind() { return this.tile.traces.length ? this.tile.traces[0].kind : "voltage"; },
    // What the plot needs besides its series: the x axis, the grid, and the AC tick labels.
    plotSpec() {
      const grid = tileGrid(this.tile);
      if (this.isOp) return { ...TIME_SPEC, grid, xLog: this.xLog, xUnit: "", xLabels: this.ordinal ? this.xy.labels : null, markers: true };
      if (!this.isAc) return { ...TIME_SPEC, grid };
      const s = this.ac;
      const mag = magUnit(this.acKind, s);
      const phase = phaseUnit(s);
      return {
        xLog: this.xLog, xUnit: "Hz", grid,
        format: {
          mag: (splits) => (s.mag === "abs" ? siTicks(splits, mag) : plainTicks(splits, mag)),
          phase: (splits) => plainTicks(splits, phase),
        },
        label: s.mag === "dbm" ? { mag: `dBm (${siFormat(s.r, "Ω")})` } : {},
        formatKey: [s.mag, s.r, s.phase, this.acKind].join(":"),
      };
    },
    specKey() { const s = this.plotSpec; return JSON.stringify([s.xLog, s.xUnit, s.grid, s.formatKey, s.label, s.xLabels || null, Boolean(s.markers)]); },
    // An op sweep plot has no run: its "run" is the sweep, while it has data to draw.
    runId() {
      if (this.isOp) return this.xy.x.length && (this.family ? this.curveList.some((c) => c.present) : this.traceInfo.some((t) => t.present)) ? `xy:${this.xy.sweepId}` : null;
      return this.traceInfo.some((t) => t.present) ? this.result.run_id : null;
    },
    // Changes whenever an op sweep plot's data or series change.
    xyKey() { return this.isOp ? JSON.stringify([this.xy.x, this.xy.curves, this.plotKey]) : null; },
    // The traces drawn, measured and exported: shown and in the latest run.
    visible() { return this.traceInfo.filter((t) => t.present && !t.hidden); },
    // The trace the readout measures: the selected one, while it is drawn.
    measured() { const s = this.selected; return s && s.present && !s.hidden ? [s] : []; },
    selected() { return this.traceInfo.find((t) => t.selected) || this.traceInfo[0]; },
    // The scale of the selected trace's axis: its unit, or for an AC trace its magnitude ("mag")
    // while that is shown and its phase ("phase") otherwise.
    selectedUnit() {
      const s = this.selected;
      if (!s) return this.isAc ? "mag" : "V";
      return this.isAc ? (s.showMag ? "mag" : "phase") : s.unit;
    },
    // The selected trace's series on that scale.
    selectedSeries() { const s = this.selected; return s ? this.measureSeries(s) + (this.isAc && !s.showMag ? 1 : 0) : 0; },
    // A family's shown curves with what the plot and the legend need: key (its series data key),
    // label (its value), present (finished ok), selected, stroke (a gradient colour) or palette, dash.
    curveList() {
      const f = this.family;
      if (!f) return [];
      return f.curves.map((c, i) => ({
        ...c, i, key: c.point ? `p${c.point.point}` : `v${i}`, label: shortValue(c.value), present: c.status === "ok", selected: c.value === f.selected,
        stroke: c.style.colour || null, palette: c.style.palette ?? 0, dash: c.style.dash || [],
      }));
    },
    selectedCurve() { return this.curveList.findIndex((c) => c.selected); },
    // Whether the legend is a colour bar: a gradient family with more curves than chips.
    legendBar() { return Boolean(this.family && this.family.scheme === "gradient" && this.curveList.length > LEGEND_CHIPS); },
    barGradient() { return `linear-gradient(to right, ${gradientStops(this.family ? this.family.theme : "light").join(", ")})`; },
    // The series a family highlights: the selected curve's (both of an AC curve's).
    focusSeries() {
      if (!this.family) return null;
      const i = this.selectedCurve;
      if (i < 0) return null;
      return this.isAc ? [2 * i, 2 * i + 1] : [i];
    },
    focusKey() { return JSON.stringify(this.focusSeries); },
    // What the plot needs to lay out its series and axes; a trace not in the run is drawn as hidden.
    plotTraces() {
      if (this.family) {
        const s = this.selected;
        const unit = s ? s.unit : "V";
        if (!this.isAc) return this.curveList.map((c) => ({ unit, hidden: !c.present, colour: c.palette, stroke: c.stroke, dash: c.dash }));
        return this.curveList.flatMap((c) => [
          { unit: "mag", hidden: !c.present || !(s && s.showMag), colour: c.palette, stroke: c.stroke, dash: c.dash },
          { unit: "phase", hidden: !c.present || !(s && s.showPhase), colour: c.palette, stroke: c.stroke, dash: c.dash.length ? c.dash : [6, 3] },
        ]);
      }
      if (!this.isAc) return this.traceInfo.map((t) => ({ unit: t.unit, hidden: t.hidden || !t.present, colour: t.colour }));
      return this.traceInfo.flatMap((t) => [
        { unit: "mag", hidden: t.hidden || !t.present || !t.showMag, colour: t.colour },
        { unit: "phase", hidden: t.hidden || !t.present || !t.showPhase, colour: t.colour, dash: true },
      ]);
    },
    plotKey() { return JSON.stringify(this.plotTraces); },
    // The traces fetched: every one in the run (hidden ones too, so showing one needs no fetch).
    fetchList() { return this.traceInfo.filter((t) => t.present).slice(0, MAX_FETCH_TRACES).map(({ probe, kind, key }) => ({ probe, kind, key })); },
    fetchKey() {
      if (this.isOp) return null;
      if (this.family) {
        const s = this.selected;
        const points = this.curveList.filter((c) => c.present).map((c) => c.point.point);
        return s && points.length ? JSON.stringify(["family", this.family.sweepId, s.probe, s.kind, points]) : null;
      }
      return this.runId ? JSON.stringify([this.runId, this.fetchList.map((t) => t.key)]) : null;
    },
    xCursors() { const c = this.view.cursors; return c && c.shown ? c : null; },
    yCursors() { const c = this.ycursor; return c && c.shown && c.y1 !== null ? c : null; },
    yUnit() { return this.yCursors ? this.yCursors.unit || "V" : this.selectedUnit; },
    // Y cursors that are shown but not yet placed on the selected trace's axis.
    yToPlace() { const c = this.ycursor; return Boolean(c && c.shown && (c.y1 === null || (c.unit || "V") !== this.selectedUnit)); },
    // A value on a scale as text: SI units for time-domain scales, the tile's units for AC ones.
    scaleFormat() {
      if (!this.isAc) return (v, unit) => (v === null || v === undefined ? "—" : siFormat(v, unit));
      return (v, unit) => (unit === "phase" ? formatPhase(v, this.ac) : formatMag(v, this.acKind, this.ac));
    },
    // Identifies the cursor times and traces a measurement belongs to; null while a cursor is dragged.
    cursorKey() { return !this.isOp && this.runId && this.xCursors ? JSON.stringify([this.runId, this.xCursors.x1, this.xCursors.x2, this.measured.map((t) => t.key)]) : null; },
    measureKey() { return this.view.dragging ? null : this.cursorKey; },
    hovering() { const t = this.view.hover; return Boolean(this.runId) && t !== null && t !== undefined; },
    overlay() {
      const s = this.selected;
      const drawn = s && s.present && !s.hidden && (!this.isAc || s.showMag || s.showPhase);
      const line = this.hovering && drawn ? this.plotted(this.selectedSeries, this.hoverX) : null;
      return {
        hover: this.runId ? this.hoverX : null,
        hoverValue: line,
        hoverUnit: this.selectedUnit,
        x: this.xCursors ? { x1: this.xCursors.x1, x2: this.xCursors.x2 } : null,
        y: this.yCursors ? { y1: this.yCursors.y1, y2: this.yCursors.y2, unit: this.yUnit } : null,
        hot: this.view.hot,
      };
    },
    // Where the crosshair is drawn and its value read: the hover x, or on a sweep plot where an X
    // cursor dragged there would land (the nearest value on an ordinal axis, a point within SNAP_PX).
    hoverX() {
      const t = this.view.hover;
      if (!this.isOp || t === null || t === undefined) return t;
      void this.dataVersion;
      return this.snapX(t);
    },
    // An op sweep plot's x as text: a number (no unit), or on an ordinal axis the value there.
    xText() { return (x) => (this.ordinal ? shortValue(this.xy.order[snapOrdinal(x, this.xy.x.length)]) : siFormat(x, "")); },
    // The study's name and type: the start of the plot label, before the chips.
    plotId() { return this.study ? [this.study.name || "Untitled", this.study.type, ...(this.point ? [this.point] : [])].join(" · ") : ""; },
    // The head label's tooltip: the label with full sweep values, when they were shortened.
    plotIdTitle() { return this.pointTitle && this.pointTitle !== this.point ? this.plotId.replace(this.point, this.pointTitle) : null; },
    // The pointer's position: the hover time and the selected trace's value there (where the
    // crosshair lines cross), dashes while the pointer is not over the group.
    position() {
      if (!this.hovering) return { x: "—", y: "—", p: "—" };
      if (this.isAc) {
        const s = this.selected;
        const drawn = s && s.present && !s.hidden;
        const mag = drawn && s.showMag ? this.plotted(this.measureSeries(s), this.view.hover) : null;
        const phase = drawn && s.showPhase ? this.plotted(this.measureSeries(s) + 1, this.view.hover) : null;
        return { x: siFormat(this.view.hover, "Hz"), y: formatMag(mag, this.acKind, this.ac), p: formatPhase(phase, this.ac) };
      }
      const v = this.overlay.hoverValue;
      const x = this.isOp ? this.xText(this.hoverX) : siFormat(this.view.hover, "s");
      return { x, y: v === null || v === undefined ? "—" : siFormat(v, this.selectedUnit) };
    },
    // The readout, for the selected trace: { head, row, columns, error }. head holds the cursor
    // times, ΔX and 1/ΔX (while the X cursors are shown) and the Y cursors; row, while the X cursors
    // are shown and the selected trace is drawn, holds its values at X1 and X2 and its gate
    // statistics. Each item is { label, text, w, cls }; `w` picks a fixed width (t: time, v: value;
    // see .readout .f in app.css). The two lines form one grid, so labels and values line up.
    readout() {
      if (this.isOp) return this.opReadout;
      if (this.isAc) return this.acReadout;
      const fmt = (v, unit) => (v === null || v === undefined ? "—" : siFormat(v, unit));
      const c = this.xCursors && this.runId ? this.xCursors : null;
      const trace = this.measured[0] || null;
      const exact = c && this.exact && this.exact.key === this.cursorKey ? this.exact : null;
      const m = exact && trace ? exact.byKey[trace.key] : null;
      // The trace's value at cursor i (time t): exact once measured, interpolated from the plot while not.
      const valueAt = (i, t) => {
        if (exact) return fmt(m ? m.values[i] : null, trace.unit);
        const v = this.plotted(this.measureSeries(trace), t);
        return v === null ? "—" : `≈${siFormat(v, trace.unit)}`;
      };
      const head = [];
      if (c) {
        const dx = c.x2 - c.x1;
        head.push(
          { label: "X1", text: siFormat(c.x1, "s"), w: "t", cls: "xc" },
          { label: "X2", text: siFormat(c.x2, "s"), w: "t", cls: "xc" },
          { label: "ΔX", text: siFormat(dx, "s"), w: "t" },
          { label: "1/ΔX", text: dx === 0 ? "—" : siFormat(1 / dx, "Hz"), w: "t" },
        );
      }
      const y = this.yCursors;
      if (y) {
        head.push(
          { label: "Y1", text: fmt(y.y1, this.yUnit), w: "v", cls: "yc" },
          { label: "Y2", text: fmt(y.y2, this.yUnit), w: "v", cls: "yc" },
          { label: "ΔY", text: fmt(y.y2 - y.y1, this.yUnit), w: "v" },
        );
      }
      if (!head.length) return null;
      const row = c && trace ? {
        trace,
        items: [
          { label: "X1", text: valueAt(0, c.x1), w: "v", cls: "xc" },
          { label: "X2", text: valueAt(1, c.x2), w: "v", cls: "xc" },
          ...GATE_STATS.map(([key, label]) => ({ label, text: exact ? fmt(m && m.gate ? m.gate[key] : null, trace.unit) : "…", w: "v", cls: "gate" })),
        ],
      } : null;
      const columns = Math.max(head.length, row ? row.items.length : 0);
      return { head, row, columns, error: c && this.measureError ? this.measureError : "" };
    },
    // An op sweep plot's readout: X1, X2 and ΔX (no ΔX on an ordinal axis, no 1/ΔX) and the Y
    // cursors; then the selected trace's (or curve's) values at X1 and X2, exact at a point and
    // interpolated (with ≈) between joined points. No gate statistics.
    // A sweep plot's values of the selected curve (or the measured trace), one per xy.x, or null.
    measuredValues() {
      if (!this.isOp) return null;
      const trace = this.measured[0] || null;
      const key = this.family ? (this.selectedCurve >= 0 ? this.curveList[this.selectedCurve].key : null) : trace && trace.key;
      return key !== null && key !== undefined ? this.xy.curves[key] || null : null;
    },
    opReadout() {
      const c = this.xCursors && this.runId ? this.xCursors : null;
      const trace = this.measured[0] || null;
      const fmt = (v, unit) => (v === null || v === undefined ? "—" : siFormat(v, unit));
      const head = [];
      if (c) {
        head.push({ label: "X1", text: this.xText(c.x1), w: "t", cls: "xc" }, { label: "X2", text: this.xText(c.x2), w: "t", cls: "xc" });
        if (!this.ordinal) head.push({ label: "ΔX", text: siFormat(c.x2 - c.x1, ""), w: "t" });
      }
      const y = this.yCursors;
      if (y) {
        head.push(
          { label: "Y1", text: fmt(y.y1, this.yUnit), w: "v", cls: "yc" },
          { label: "Y2", text: fmt(y.y2, this.yUnit), w: "v", cls: "yc" },
          { label: "ΔY", text: fmt(y.y2 - y.y1, this.yUnit), w: "v" },
        );
      }
      if (!head.length) return null;
      const values = this.measuredValues;
      const at = (x) => {
        const got = values ? xyValueAt(x, this.xy.x, values, this.xLog) : null;
        return got ? `${got.exact ? "" : "≈"}${siFormat(got.value, trace.unit)}` : "—";
      };
      const row = c && trace && values ? { trace, items: [{ label: "X1", text: at(c.x1), w: "v", cls: "xc" }, { label: "X2", text: at(c.x2), w: "v", cls: "xc" }] } : null;
      return { head, row, columns: Math.max(head.length, row ? row.items.length : 0), error: "" };
    },
    // The readout row's name and colour: the selected trace, or for a family the selected curve.
    rowName() {
      if (this.family) return this.family.selected === null ? "" : `${this.family.axis.label}=${shortValue(this.family.selected)}`;
      return this.readout && this.readout.row ? this.readout.row.trace.label : "";
    },
    rowClass() { return this.family ? (this.selectedCurve >= 0 && !this.curveList[this.selectedCurve].stroke ? "tc" + this.curveList[this.selectedCurve].palette : "") : (this.readout && this.readout.row ? "tc" + this.readout.row.trace.colour : ""); },
    rowStyle() { const c = this.family && this.selectedCurve >= 0 ? this.curveList[this.selectedCurve] : null; return c && c.stroke ? { color: c.stroke } : {}; },
    // An AC tile's readout: the X cursor frequencies, their ratio and its size in decades (log axis)
    // or ΔX (linear axis); then, on the selected trace's row, its magnitude and phase at X1 and X2 and
    // the Y cursors, in the tile's units. No gate statistics.
    acReadout() {
      const s = this.ac;
      const c = this.xCursors && this.runId ? this.xCursors : null;
      const trace = this.measured[0] || null;
      const exact = c && this.exact && this.exact.key === this.cursorKey ? this.exact : null;
      const m = exact && trace ? exact.byKey[trace.key] : null;
      const at = (i, f, part) => {
        if (exact) {
          const entry = m ? m.values[i] : null;
          const raw = entry ? entry[part] : null;
          return part === "magnitude" ? formatMag(convertMag(raw, trace.kind, s), trace.kind, s) : formatPhase(convertPhase(raw, s), s);
        }
        const v = this.plotted(this.measureSeries(trace) + (part === "phase" ? 1 : 0), f);
        const text = part === "magnitude" ? formatMag(v, trace.kind, s) : formatPhase(v, s);
        return text === "—" ? text : `≈${text}`;
      };
      const head = [];
      if (c) {
        const ratio = c.x1 !== 0 ? c.x2 / c.x1 : null;
        head.push(
          { label: "X1", text: siFormat(c.x1, "Hz"), w: "t", cls: "xc" },
          { label: "X2", text: siFormat(c.x2, "Hz"), w: "t", cls: "xc" },
          { label: "X2/X1", text: ratio && ratio > 0 ? plainFormat(ratio) : "—", w: "t" },
          this.xLog
            ? { label: "dec", text: ratio && ratio > 0 ? plainFormat(Math.log10(ratio)) : "—", w: "t" }
            : { label: "ΔX", text: siFormat(c.x2 - c.x1, "Hz"), w: "t" },
        );
      }
      // The Y cursors belong to the selected trace's magnitude or phase axis, so they go on its row.
      const y = this.yCursors;
      const yItems = [];
      if (y) {
        const fmt = this.scaleFormat;
        yItems.push(
          { label: "Y1", text: fmt(y.y1, this.yUnit), w: "v", cls: "yc" },
          { label: "Y2", text: fmt(y.y2, this.yUnit), w: "v", cls: "yc" },
          { label: "ΔY", text: this.yUnit === "phase" ? formatPhase(y.y2 - y.y1, s) : (s.mag === "abs" ? siFormat(y.y2 - y.y1, magUnit(this.acKind, s)) : plainFormat(y.y2 - y.y1, "dB")), w: "v" },
        );
      }
      const rowTrace = trace || (yItems.length ? this.selected : null);
      const items = [
        // A hidden magnitude or phase is left out.
        ...(c && trace ? [
          trace.showMag && { label: "X1", text: at(0, c.x1, "magnitude"), w: "v", cls: "xc" },
          trace.showPhase && { label: "∠X1", text: at(0, c.x1, "phase"), w: "v", cls: "xc" },
          trace.showMag && { label: "X2", text: at(1, c.x2, "magnitude"), w: "v", cls: "xc" },
          trace.showPhase && { label: "∠X2", text: at(1, c.x2, "phase"), w: "v", cls: "xc" },
        ].filter(Boolean) : []),
        ...yItems,
      ];
      if (!head.length && !(rowTrace && items.length)) return null;
      const row = rowTrace && items.length ? { trace: rowTrace, items } : null;
      const columns = Math.max(head.length, row ? row.items.length : 0);
      return { head, row, columns, error: c && this.measureError ? this.measureError : "" };
    },
  },
  watch: {
    runId() { this.failure = ""; this.adoptRun(); },
    // New sweep plot data: drawn, and the x range follows it (refitting the group) until the user
    // zooms or pans away from the range it last fitted.
    xyKey(key) {
      if (!key) return;
      this.applyData();
      this.fitAxes();
      if (this.runId && this.view.x && sameRange(this.view.x, this.autoX)) { this.pendingAuto = true; this.$emit("fit"); }
    },
    fetchKey(key) { if (key) this.schedule(); },
    focusKey() { if (this.plot) this.plot.setFocus(this.focusSeries); },
    plotKey() {
      if (!this.plot) return;
      this.plot.setTraces(this.plotTraces);
      this.applyData();
      this.fitAxes();
    },
    // New units, frequency scale or grid: the plot is rebuilt and the data converted again. A new
    // magnitude unit (or impedance) refits the magnitude axis, a new phase unit the phase axis, and
    // Y cursors on a refitted axis are placed again. A log axis needs a range above 0 Hz, or it fits.
    specKey() {
      if (!this.plot) return;
      const before = this.lastAc || {};
      const now = this.ac || {};
      const magChanged = before.mag !== now.mag || before.r !== now.r;
      const phaseChanged = before.phase !== now.phase;
      this.lastAc = { ...now };
      this.plot.setSpec(this.plotSpec);
      if (magChanged) this.y.mag = false;
      if (phaseChanged) this.y.phase = false;
      this.applyData();
      this.fitAxes();
      const c = this.ycursor;
      if (c && c.shown && ((magChanged && c.unit === "mag") || (phaseChanged && c.unit === "phase"))) this.placeY();
      if (this.xLog && this.view.x && !(this.view.x[0] > 0)) this.fit();
      else if (this.view.x) this.plot.setX(...this.view.x);
    },
    "view.x"(range) {
      if (this.pendingAuto) { this.autoX = range; this.pendingAuto = false; }
      if (range) { this.x = range; this.plot.setX(...range); this.schedule(); }
    },
    // Moved into a new group: it keeps showing the range it had.
    view(next) { if (!next.x) { if (this.x) this.$emit("x-range", this.x); else this.adoptRun(); } },
    fitSignal() { this.fit(); },
    overlay: { deep: true, handler(next) { if (this.plot) this.plot.setOverlay(next); } },
    measureKey(key) { if (key) this.measure(); },
    axisWidth: { deep: true, handler(px) { if (this.plot) this.plot.setAxisMin(px || {}); } },
    // Shown for the first time, or the selection moved to the other axis: Y1 and Y2 are placed at
    // one third and two thirds of the selected trace's axis.
    yToPlace(place) { if (place) this.placeY(); },
    // Shown again: the plot resizes itself (its ResizeObserver), then fetches and measures what changed while hidden.
    shown(shown) {
      if (!shown) return;
      if (this.pending.fetch) { this.pending.fetch = false; this.schedule(); }
      if (this.pending.measure) { this.pending.measure = false; if (this.measureKey) this.measure(); }
    },
  },
  mounted() {
    this.y = {}; // value axes (by scale) the user has zoomed or panned
    this.lastAc = this.ac ? { ...this.ac } : null;
    this.timer = 0;
    this.pending = { fetch: false, measure: false }; // asked for while the tab was hidden
    this.controller = null;
    this.lastWidth = 0;
    this.fetched = null; // { time, byKey: { trace key: values } } from the last fetch
    this.x = this.view.x;
    this.plot = createWaveformPlot(this.$refs.plot, {
      onXRange: (min, max) => { if (max > min) this.$emit("x-range", [min, max]); },
      onYRange: (unit, min, max) => { if (max > min) { this.y[unit] = true; this.plot.setY(unit, min, max); } },
      onFit: () => this.fit(),
      yPannable: (unit) => Boolean(this.y[unit]),
      selectedUnit: () => this.selectedUnit,
      onHover: (t) => this.$emit("hover", t),
      onHot: (name) => this.$emit("hot", name),
      onCursorDrag: (name, value) => {
        // On an ordinal axis, X cursors sit on the values.
        if (name[0] === "x") this.$emit("x-cursor", { name, value: this.snapX(value) });
        else this.$emit("y-cursor", { [name]: this.snapY(value) });
      },
      onCursorRelease: (name) => { if (name[0] === "x") this.$emit("x-release"); },
      onAxisWidth: (needs) => this.$emit("axis-width", needs),
      // In a family, the curve nearest the pointer is highlighted, and a click selects it.
      onPick: (index) => { const value = this.family ? this.curveAt(index) : null; if (value !== null) this.$emit("pick-curve", value); },
      // The labels follow the plotting area's edges; a narrower plotting area needs fewer samples.
      onLayout: (left, width, top) => {
        this.labelLeft = left;
        this.labelTop = top;
        this.labelRight = Math.max(0, this.$refs.plot.clientWidth - left - width);
        if (width > 0 && width !== this.lastWidth) { this.lastWidth = width; if (this.plot) this.schedule(); }
      },
    }, this.plotTraces, this.plotSpec);
    if (this.axisWidth) this.plot.setAxisMin(this.axisWidth);
    this.plot.setOverlay(this.overlay);
    this.plot.setFocus(this.focusSeries);
    this.measureController = null;
    this.labelLeft = this.plot.plotLeft;
    this.labelTop = this.plot.plotTop;
    this.labelRight = Math.max(0, this.$refs.plot.clientWidth - this.plot.plotLeft - this.plot.plotWidth);
    this.resize = new ResizeObserver(() => {
      const width = this.plot.plotWidth;
      if (width > 0 && width !== this.lastWidth) { this.lastWidth = width; this.schedule(); }
    });
    this.resize.observe(this.$refs.plot);
    if (this.x) this.plot.setX(...this.x);
    if (this.isOp) { this.applyData(); this.fitAxes(); }
    this.adoptRun();
    this.schedule();
    if (this.measureKey) this.measure();
    if (this.yToPlace) this.placeY();
  },
  beforeUnmount() {
    clearTimeout(this.timer);
    if (this.controller) this.controller.abort();
    if (this.measureController) this.measureController.abort();
    this.resize.disconnect();
    this.plot.destroy();
  },
  methods: {
    // A group whose time range has not been set takes the full range of the first run it plots.
    adoptRun() {
      if (!this.runId || this.view.x) return;
      if (this.isOp) this.pendingAuto = true;
      this.$emit("x-range", this.isOp ? xySpan(this.xy) : runSpan(this.result));
    },
    fit() { this.y = {}; this.$emit("fit"); this.fitAxes(); this.schedule(); },
    // Where a dragged X cursor lands on a sweep plot: on an ordinal axis, the nearest value; on a
    // linear or log axis, a point of the measured curve within SNAP_PX pixels, else where it is.
    snapX(value) {
      if (!this.isOp) return value;
      if (this.ordinal) return snapOrdinal(value, this.xy.x.length);
      return snapToPoint(value, this.xy.x, this.measuredValues, (v) => (this.plot ? this.plot.xToPx(v) : NaN));
    },
    // Where a dragged Y cursor lands on a sweep plot: the value of a point of the measured curve in
    // the visible x range within SNAP_PX pixels, else where it is.
    snapY(value) {
      const values = this.measuredValues;
      if (!this.isOp || !values || !this.plot) return value;
      const [lo, hi] = this.plot.xRange || [-Infinity, Infinity];
      const ys = values.filter((v, i) => Number.isFinite(v) && this.xy.x[i] >= lo && this.xy.x[i] <= hi);
      return snapToPoint(value, ys, null, (v) => this.plot.yToPx(v, this.yUnit));
    },
    placeY() {
      if (!this.plot) return;
      const unit = this.selectedUnit;
      const [y1, y2] = thirds(this.plot.yRange(unit));
      this.$emit("y-cursor", { y1, y2, unit });
    },
    schedule() {
      clearTimeout(this.timer);
      if (!this.shown) { this.pending.fetch = true; return; }
      this.timer = setTimeout(() => this.load(), FETCH_DEBOUNCE_MS);
    },
    // Hand the fetched data to the plot, one array per trace in the tile's order (none for a trace
    // that was not fetched, so it draws no line).
    // An AC trace's magnitude and phase are converted to the tile's units here, so a change of
    // units needs no new fetch.
    applyData() {
      if (!this.plot) return;
      const fetched = this.fetched || { time: [], byKey: {} };
      let series;
      if (this.isOp) {
        // An op sweep plot's series: each drawn curve (family) or trace, from data already here.
        const keys = this.family ? this.curveList.map((c) => c.key) : this.traceInfo.map((t) => t.key);
        this.fetched = { time: this.xy.x, byKey: {} };
        this.plot.setData(this.xy.x, keys.map((k) => this.xy.curves[k] || null));
        this.dataVersion += 1;
        return;
      }
      if (this.family) {
        const s = this.ac;
        const kind = this.selected ? this.selected.kind : "voltage";
        series = this.curveList.flatMap((c) => {
          const got = c.present ? fetched.byKey[c.key] : null;
          if (!this.isAc) return [got || null];
          if (!got || !got.mag) return [null, null];
          return [got.mag.map((v) => convertMag(v, kind, s)), got.phase.map((v) => convertPhase(v, s))];
        });
      } else if (this.isAc) {
        const s = this.ac;
        series = this.traceInfo.flatMap((t) => {
          const got = t.present ? fetched.byKey[t.key] : null;
          if (!got || !got.mag) return [null, null];
          return [got.mag.map((v) => convertMag(v, t.kind, s)), got.phase.map((v) => convertPhase(v, s))];
        });
      } else {
        series = this.traceInfo.map((t) => (t.present ? fetched.byKey[t.key] || null : null));
      }
      this.plot.setData(fetched.time, series);
      this.dataVersion += 1;
    },
    // Fit each value axis the user has not zoomed to its drawn series over the visible x range.
    fitAxes() {
      const range = this.view.x;
      if (!this.fetched || !this.plot) return;
      const data = this.plot.data;
      const specs = this.plotTraces;
      for (const unit of new Set(specs.map((spec) => spec.unit))) {
        if (this.y[unit]) continue;
        const all = [];
        const inside = [];
        specs.forEach((spec, k) => {
          const values = data[k + 1];
          if (spec.unit !== unit || spec.hidden || !values) return;
          values.forEach((v, i) => {
            if (v === null || !Number.isFinite(v)) return;
            all.push(v);
            if (range && data[0][i] >= range[0] && data[0][i] <= range[1]) inside.push(v);
          });
        });
        if (all.length) this.plot.setY(unit, ...fitRange(inside.length ? inside : all));
      }
    },
    // The first series of a trace in the plot; in a family, the selected curve's.
    measureSeries(trace) {
      if (this.family) return Math.max(this.selectedCurve, 0) * (this.isAc ? 2 : 1);
      return trace.series;
    },
    // The family value of series `index`, or null.
    curveAt(index) {
      if (index === null || index === undefined) return null;
      const c = this.curveList[this.isAc ? Math.floor(index / 2) : index];
      return c && c.present ? c.value : null;
    },
    // A family's curves for the selected trace, resampled by the server onto one x array.
    async loadFamily() {
      const s = this.selected;
      const range = this.view.x;
      const width = this.plot.plotWidth;
      const curves = this.curveList.filter((c) => c.present);
      if (!s || !range || !(width > 0) || !curves.length) return;
      if (this.controller) this.controller.abort();
      const controller = new AbortController();
      this.controller = controller;
      const body = { probe: s.probe, kind: s.kind, points: curves.map((c) => c.point.point), width,
        ...(this.isAc ? { f0: range[0], f1: range[1], scale: this.xLog ? "log" : "lin" } : { t0: range[0], t1: range[1] }) };
      try {
        const response = await fetch(`/api/sweeps/${this.family.sweepId}/curves`, {
          method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), signal: controller.signal,
        });
        const data = await response.json().catch(() => ({}));
        if (!response.ok) { this.failure = response.status === 404 ? "gone" : (data.error || response.statusText); return; }
        this.failure = "";
        const byKey = {};
        for (const got of data.curves) {
          if (got.status) continue;
          byKey[`p${got.point}`] = this.isAc ? { mag: got.magnitude, phase: got.phase } : got.values;
        }
        this.fetched = { time: data.x, byKey };
        this.applyData();
        this.fitAxes();
      } catch (error) {
        if (error.name !== "AbortError") this.failure = error.message;
      } finally {
        if (this.controller === controller) this.controller = null;
      }
    },
    async load() {
      if (this.isOp) return;
      if (!this.shown) { this.pending.fetch = true; return; }
      if (this.family) { await this.loadFamily(); return; }
      const runId = this.runId;
      const range = this.view.x;
      const width = this.plot.plotWidth;
      const traces = this.fetchList;
      if (!runId || !range || !(width > 0) || !traces.length) return;
      if (this.controller) this.controller.abort();
      const controller = new AbortController();
      this.controller = controller;
      const refs = traces.map(({ probe, kind }) => ({ probe, kind }));
      const body = this.isAc
        ? { traces: refs, f0: range[0], f1: range[1], width, scale: this.xLog ? "log" : "lin" }
        : { traces: refs, t0: range[0], t1: range[1], width };
      try {
        const response = await fetch(`/api/runs/${runId}/waveforms`, {
          method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), signal: controller.signal,
        });
        const data = await response.json().catch(() => ({}));
        if (!response.ok) { this.failure = response.status === 404 ? "gone" : (data.error || response.statusText); return; }
        this.failure = "";
        const byKey = {};
        traces.forEach((t, i) => {
          const got = data.traces[i];
          byKey[t.key] = this.isAc ? { mag: got.magnitude, phase: got.phase } : got.values;
        });
        this.fetched = { time: this.isAc ? data.frequency : data.time, byKey };
        this.applyData();
        this.fitAxes();
      } catch (error) {
        if (error.name !== "AbortError") this.failure = error.message;
      } finally {
        if (this.controller === controller) this.controller = null;
      }
    },
    // Series i's value at t on the plotted data (approximate where the data is decimated), along a
    // straight line in log10(f) on a log frequency axis.
    plotted(i, t) {
      void this.dataVersion;
      const data = this.plot ? this.plot.data : [[]];
      const values = data[i + 1];
      return values ? interpolate(data[0], values, t, this.xLog) : null;
    },
    // Exact values at X1 and X2 and the gate statistics of each visible trace, from the server's
    // full-resolution data: one request per trace, in parallel, under one abort controller.
    async measure() {
      const key = this.measureKey;
      const c = this.xCursors;
      const traces = this.measured;
      if (!key || !c) return;
      if (!this.shown) { this.pending.measure = true; return; }
      if (this.measureController) this.measureController.abort();
      const controller = new AbortController();
      this.measureController = controller;
      const lo = Math.min(c.x1, c.x2);
      const hi = Math.max(c.x1, c.x2);
      const one = async (trace) => {
        const body = this.isAc
          ? { probe: trace.probe, kind: trace.kind, frequencies: [c.x1, c.x2], scale: this.xLog ? "log" : "lin" }
          : { probe: trace.probe, kind: trace.kind, times: [c.x1, c.x2], gate: lo < hi ? { t0: lo, t1: hi } : null, options: {} };
        const response = await fetch(`/api/runs/${this.runId}/measure`, {
          method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), signal: controller.signal,
        });
        const data = await response.json().catch(() => ({}));
        if (!response.ok) throw new Error(data.error || response.statusText);
        if (this.isAc) return [trace.key, { values: data.values, gate: null }];
        return [trace.key, { values: data.values.map((entry) => entry.value), gate: data.gate }];
      };
      try {
        const results = await Promise.all(traces.map(one));
        this.measureError = "";
        this.exact = { key, byKey: Object.fromEntries(results) };
      } catch (error) {
        if (error.name !== "AbortError") this.measureError = error.message;
      } finally {
        if (this.measureController === controller) this.measureController = null;
      }
    },
    // Labels for the PNG's key, one per series (an AC trace's magnitude and phase), and the
    // cursor readout's lines as shown under the plot.
    png(title) {
      if (this.family) return this.familyPng(title);
      const labels = this.isAc ? this.traceInfo.flatMap((t) => [`${t.label} |A|`, `${t.label} phase`]) : this.traceInfo.map((t) => t.label);
      const r = this.readout;
      const readout = [];
      if (r && r.head.length) readout.push({ name: "", items: r.head });
      if (r && r.row) readout.push({ name: r.row.trace.label, colour: r.row.trace.colour, items: r.row.items });
      return this.plot.toPng({ title, labels, readout });
    },
    // A family's PNG: the curves in light-theme colours, the legend (chips or colour bar) in place of
    // the key, and the readout with the selected curve's name.
    familyPng(title) {
      const f = this.family;
      const count = this.curveList.length;
      const light = (c) => (c.stroke ? curveStyle(c.rank, count, f.scheme, "light").colour : LIGHT_TOKENS.traces[c.palette % TRACE_COLOURS]);
      const strokes = this.curveList.flatMap((c) => {
        const colour = c.stroke ? light(c) : null;
        return this.isAc ? [colour, colour] : [colour];
      });
      const legend = this.legendBar
        ? { bar: { stops: gradientStops("light"), name: f.axis.label, first: this.curveList[0].value, last: this.curveList[count - 1].value,
            marks: this.curveList.filter((c) => c.status !== "pending").map((c) => (count > 1 ? c.rank / (count - 1) : 0.5)) } }
        : { chips: this.curveList.map((c) => ({ label: c.value, colour: light(c), dash: c.dash, failed: c.status === "error" })) };
      const r = this.readout;
      const readout = [];
      if (r && r.head.length) readout.push({ name: "", items: r.head });
      if (r && r.row) readout.push({ name: f.selected === null ? "" : `${f.axis.label}=${f.selected}`, colour: 0, items: r.row.items });
      return this.plot.toPng({ title, labels: [], readout, strokes, legend });
    },
    markPos(c) { const n = this.curveList.length; return `${(n > 1 ? c.rank / (n - 1) : 0.5) * 100}%`; },
    // A chip's line sample: its colour, and dashed or dotted like its curve.
    swatchStyle(c) {
      const style = !c.dash.length ? "solid" : c.dash[0] > 2 ? "dashed" : "dotted";
      return { borderTopColor: c.stroke || `var(--plot-trace-${c.palette})`, borderTopStyle: style };
    },
    curveTitle(c) {
      const name = `${this.family.axis.label}=${c.value}`;
      if (c.status === "error") return `${name}: failed — ${c.error}`;
      if (c.status === "pending") return `${name}: not finished yet`;
      return `${name}: click to select`;
    },
    // The probe and kind of the tile's trace `index`, as the trace actions take them.
    traceArgs(index) { const trace = this.tile.traces[index]; return trace ? { probe: trace.probe, kind: trace.kind } : null; },
    // The show_ac_parts parameters that flip one part ("mag" or "phase") of the tile's trace `index`.
    partArgs(index, part) {
      const trace = this.tile.traces[index];
      if (!trace) return null;
      return { ...this.traceArgs(index), [part === "mag" ? "magnitude" : "phase"]: (part === "mag" ? trace.showMag : trace.showPhase) === false };
    },
    chipTitle(t) { return `${t.label}: click to select, drag onto another chart of this study to copy it there`; },
  },
  template: `
    <div class="plot" ref="plot"></div>
    <div class="plot-label head" :style="{ left: labelLeft + 'px', maxWidth: 'calc(100% - ' + (labelLeft + 8) + 'px)' }">
      <span class="id" :title="plotIdTitle">{{ plotId }}</span>
      <span v-if="selected" class="pos" :class="['tc' + selected.colour, { blank: !hovering }]" :title="'Pointer position on ' + selected.label">
        <Icon name="trip_origin" class="ring"/><span class="f t">{{ position.x }}</span>,<span class="f v">{{ position.y }}</span><template v-if="isAc">,<span class="f v">{{ position.p }}</span></template>
      </span>
    </div>
    <div v-if="family" class="plot-label chips legend" :style="{ right: labelRight + 'px', top: labelTop + 'px' }" :aria-label="'Curves of ' + family.axis.label">
      <div v-if="legendBar" class="legend-bar">
        <span class="lb-name" :title="family.axis.name !== family.axis.label ? family.axis.name : null">{{ family.axis.label }}</span>
        <span class="lb-end" :title="family.axis.label + ' = ' + curveList[0].value">{{ curveList[0].label }}</span>
        <span class="lb-track" :style="{ background: barGradient }">
          <button v-for="c in curveList" :key="c.key" type="button" class="lb-mark" :class="{ selected: c.selected, failed: c.status === 'error', pending: c.status === 'pending'}"
                  :style="{ left: markPos(c) }" :title="curveTitle(c)" :aria-label="'Select curve ' + family.axis.label + '=' + c.value" :aria-pressed="String(c.selected)"
                  :disabled="!c.present" @click="$emit('pick-curve', c.value)"></button>
        </span>
        <span class="lb-end" :title="family.axis.label + ' = ' + curveList[curveList.length - 1].value">{{ curveList[curveList.length - 1].label }}</span>
      </div>
      <template v-else>
        <span v-for="c in curveList" :key="c.key" class="trace-chip curve-chip" :class="{ selected: c.selected, failed: c.status === 'error', pending: c.status === 'pending' }"
              role="button" :tabindex="c.present ? 0 : -1" :aria-pressed="String(c.selected)" :aria-label="'Select curve ' + family.axis.label + '=' + c.value" :title="curveTitle(c)"
              @click="c.present && $emit('pick-curve', c.value)" @keydown.enter.self.prevent="c.present && $emit('pick-curve', c.value)" @keydown.space.self.prevent="c.present && $emit('pick-curve', c.value)">
          <span class="swatch" aria-hidden="true" :style="swatchStyle(c)"></span>
          <span class="name">{{ c.label }}</span>
          <span v-if="c.status === 'error'" class="note">failed</span><span v-else-if="c.status === 'pending'" class="note">pending</span>
        </span>
      </template>
    </div>
    <div v-else class="plot-label chips" :style="{ right: labelRight + 'px', top: labelTop + 'px' }">
      <span v-for="t in traceInfo" :key="t.key" class="trace-chip" :class="['tc' + t.colour, { selected: t.selected, hidden: t.hidden, absent: runDone && !t.present }]"
            role="button" tabindex="0" :aria-pressed="String(t.selected)" :aria-label="'Select trace ' + t.label" :title="chipTitle(t)"
            :data-trace="t.key" @pointerdown="$emit('chip-down', t.i, $event)" @keydown.enter.self.prevent="$emit('select-trace', t.i)" @keydown.space.self.prevent="$emit('select-trace', t.i)">
        <span class="name">{{ t.label }}</span>
        <span v-if="runDone && !t.present" class="note">not in the latest run</span>
        <span class="sep" aria-hidden="true"></span>
        <template v-if="isAc">
          <button type="button" class="chip-btn part" data-action="show_ac_parts" :class="{ off: !t.showMag }" @click="act('show_ac_parts', tile.id, partArgs(t.i, 'mag'))" :aria-pressed="String(t.showMag)"
                  :title="(t.showMag ? 'Hide' : 'Show') + ' the magnitude of ' + t.label" :aria-label="(t.showMag ? 'Hide' : 'Show') + ' magnitude of ' + t.label">
            <span class="glyph"><span class="bars">{{ t.kind === 'current' ? 'I' : 'V' }}</span></span></button>
          <button type="button" class="chip-btn part" data-action="show_ac_parts" :class="{ off: !t.showPhase }" @click="act('show_ac_parts', tile.id, partArgs(t.i, 'phase'))" :aria-pressed="String(t.showPhase)"
                  :title="(t.showPhase ? 'Hide' : 'Show') + ' the phase of ' + t.label + ' (dashed)'" :aria-label="(t.showPhase ? 'Hide' : 'Show') + ' phase of ' + t.label">
            <AngleSign/></button>
        </template>
        <button type="button" class="chip-btn" data-action="show_trace hide_trace" @click="act(t.hidden ? 'show_trace' : 'hide_trace', tile.id, traceArgs(t.i))" :title="(t.hidden ? 'Show ' : 'Hide ') + t.label" :aria-label="(t.hidden ? 'Show trace ' : 'Hide trace ') + t.label"
                :aria-pressed="String(!t.hidden)"><Icon :name="t.hidden ? 'visibility_off' : 'visibility'"/></button>
        <button type="button" class="chip-btn" data-action="remove_trace" @click="act('remove_trace', tile.id, traceArgs(t.i))" :title="'Remove ' + t.label" :aria-label="'Remove trace ' + t.label"><Icon name="close"/></button>
      </span>
    </div>
    <slot name="notice"></slot>
    <div v-if="readout" class="readout" :style="{ gridTemplateColumns: 'max-content repeat(' + readout.columns + ', max-content max-content)' }">
      <template v-if="readout.head.length">
        <span class="tname"></span>
        <template v-for="(item, i) in readout.head" :key="'h' + i"><b :class="item.cls">{{ item.label }}</b><span class="f" :class="item.w">{{ item.text }}</span></template>
        <template v-for="k in readout.columns - readout.head.length" :key="'hp' + k"><span></span><span></span></template>
      </template>
      <template v-if="readout.row">
        <span class="tname" :class="rowClass" :style="rowStyle" :title="family && family.selected !== null ? family.axis.label + ' = ' + family.selected : null">{{ rowName }}</span>
        <template v-for="(item, i) in readout.row.items" :key="'r' + i"><b :class="item.cls">{{ item.label }}</b><span class="f" :class="item.w">{{ item.text }}</span></template>
        <template v-for="k in readout.columns - readout.row.items.length" :key="'rp' + k"><span></span><span></span></template>
      </template>
      <span v-if="readout.error" class="errtext full">{{ readout.error }}</span>
    </div>
    <div v-if="failure === 'gone'" class="state muted">The run is no longer on the server; run the study again.</div>
    <div v-else-if="failure" class="state errtext">{{ failure }}</div>`,
};

// A sweep tile's role bar, above its plot. With a family: the probe it plots (a menu of the
// tile's traces when it has several, with entries to remove each, and on an AC tile its magnitude
// and phase toggles), then a sweep plot's x and scale menus, then the
// family menu (none or an axis), the subset menu and its editor. Then, for every other axis, a
// slice: its axis menu (offering the family axis, to swap) and a stepper. axes, roles: see
// family.js; family: Workspace.familyOf, or null; traces: [{ i, label, kind, colour, selected,
// showMag, showPhase }]. Emits family (key, "" for none), slice-axis (slice key, chosen key), step
// (key, ±1), subset, select-trace (index) and toggle-part (index, "mag" | "phase").
const SweepRoleBar = {
  components: { AngleSign },
  // A sweep plot tile's bar also has xAxes (every axis; `axes` is then every axis but x), its x
  // scale and the scales its x axis offers; its x menu and scale menu follow the probe, and it emits
  // x (key) and scale (lin, log or ordinal).
  props: { axes: Array, roles: Object, family: Object, subset: Object, label: String, traces: { type: Array, default: () => [] }, isAc: Boolean,
    xAxes: { type: Array, default: null }, scale: { type: String, default: "" }, scales: { type: Array, default: () => [] } },
  emits: ["family", "slice-axis", "step", "subset", "select-trace", "toggle-part", "x", "scale"],
  computed: {
    slices() { return this.axes.filter((a) => a.key in this.roles.slices); },
    mode() { return (this.subset && this.subset.mode) || "all"; },
    subsetItems() { return [["all", "All"], ["nth", "Every nth"], ["range", "Range"], ["pick", "Pick"]]; },
    scaleNames() { return { lin: "linear", log: "log", ordinal: "ordinal" }; },
    // Whether the family menu is shown: always, but for a one-axis sweep plot (x is its only role).
    hasFamily() { return !this.xAxes || this.axes.length > 0; },
    values() { return this.family ? this.family.axis.values : []; },
    nth() { return this.subset && Number.isInteger(this.subset.n) ? this.subset.n : 2; },
    from() { return this.subset && this.values.includes(this.subset.from) ? this.subset.from : this.values[0]; },
    to() { return this.subset && this.values.includes(this.subset.to) ? this.subset.to : this.values[this.values.length - 1]; },
    picked() { return this.subset && Array.isArray(this.subset.pick) ? this.subset.pick : []; },
    trace() { return this.traces.find((t) => t.selected) || this.traces[0] || null; },
  },
  methods: {
    short: shortValue,
    sliceItems(axis) {
      const items = [[axis.key, axis.label]];
      const family = this.axes.find((a) => a.key === this.roles.family);
      if (family) items.push([family.key, family.label]);
      return items;
    },
    at(axis) { return axis.values.indexOf(this.roles.slices[axis.key]); },
    setMode(mode) {
      if (mode === "nth") this.$emit("subset", { mode, n: this.nth });
      else if (mode === "range") this.$emit("subset", { mode, from: this.from, to: this.to });
      else if (mode === "pick") this.$emit("subset", { mode, pick: this.picked.length ? this.picked : [...this.values] });
      else this.$emit("subset", { mode: "all" });
    },
    setN(text) { const n = Math.floor(Number(text)); if (n >= 2) this.$emit("subset", { mode: "nth", n }); },
    setRange(end, value) { this.$emit("subset", { mode: "range", from: this.from, to: this.to, [end]: value }); },
    togglePick(value, on) {
      const set = new Set(this.picked);
      if (on) set.add(value); else set.delete(value);
      this.$emit("subset", { mode: "pick", pick: this.values.filter((v) => set.has(v)) });
    },
  },
  template: `
    <div class="role-bar" role="toolbar" :aria-label="'Sweep roles of ' + label">
      <span v-if="family && trace" class="rb-group rb-probe">
        <select v-if="traces.length > 1" :class="'tc' + trace.colour" :value="trace.i" @change="$emit('select-trace', Number($event.target.value))"
                :aria-label="'Probe of ' + label" title="The probe whose curves are plotted">
          <option v-for="t in traces" :key="t.i" :value="t.i">{{ t.label }}</option>
        </select>
        <span v-else class="rb-trace" :class="'tc' + trace.colour">{{ trace.label }}</span>
        <template v-if="isAc">
          <button type="button" class="chip-btn part" :class="['tc' + trace.colour, { off: !trace.showMag }]" @click="$emit('toggle-part', trace.i, 'mag')" :aria-pressed="String(trace.showMag)"
                  :title="(trace.showMag ? 'Hide' : 'Show') + ' the magnitude curves'" :aria-label="(trace.showMag ? 'Hide' : 'Show') + ' magnitude of ' + trace.label">
            <span class="glyph"><span class="bars">{{ trace.kind === 'current' ? 'I' : 'V' }}</span></span></button>
          <button type="button" class="chip-btn part" :class="['tc' + trace.colour, { off: !trace.showPhase }]" @click="$emit('toggle-part', trace.i, 'phase')" :aria-pressed="String(trace.showPhase)"
                  :title="(trace.showPhase ? 'Hide' : 'Show') + ' the phase curves (dashed)'" :aria-label="(trace.showPhase ? 'Hide' : 'Show') + ' phase of ' + trace.label">
            <AngleSign/></button>
        </template>
      </span>
      <span v-if="xAxes" class="rb-group">
        <span class="rb-label">x:</span>
        <select :value="roles.x" @change="$emit('x', $event.target.value)" :aria-label="'x axis of ' + label"
                title="x: the swept axis plotted along x; choose another axis to swap their roles">
          <option v-for="a in xAxes" :key="a.key" :value="a.key">{{ a.label }}</option>
        </select>
        <select :value="scale" @change="$emit('scale', $event.target.value)" :aria-label="'x scale of ' + label" title="x scale">
          <option v-for="s in scales" :key="s" :value="s">{{ scaleNames[s] }}</option>
        </select>
      </span>
      <span v-if="hasFamily" class="rb-group">
        <span class="rb-label">family:</span>
        <select :value="roles.family === null ? '' : roles.family" @change="$emit('family', $event.target.value)" :aria-label="'Family of ' + label"
                title="Family: the axis whose values become the curves, or none for one point">
          <option value="">none</option>
          <option v-for="a in axes" :key="a.key" :value="a.key">{{ a.label }}</option>
        </select>
      </span>
      <span v-if="family" class="rb-group">
        <select :value="mode" @change="setMode($event.target.value)" :aria-label="'Curves of ' + label" title="Which family values to show">
          <option v-for="[value, text] in subsetItems" :key="value" :value="value">{{ text }}</option>
        </select>
        <label v-if="mode === 'nth'" class="rb-edit">n <input type="number" min="2" step="1" :value="nth" @change="setN($event.target.value)" aria-label="Show every nth value, n"></label>
        <template v-else-if="mode === 'range'">
          <select :value="from" @change="setRange('from', $event.target.value)" aria-label="First value"><option v-for="v in values" :key="v" :value="v" :title="v">{{ short(v) }}</option></select>
          <span class="rb-label">to</span>
          <select :value="to" @change="setRange('to', $event.target.value)" aria-label="Last value"><option v-for="v in values" :key="v" :value="v" :title="v">{{ short(v) }}</option></select>
        </template>
        <details v-else-if="mode === 'pick'" class="rb-pick">
          <summary>{{ picked.length }} of {{ values.length }}</summary>
          <div class="rb-pick-list">
            <label v-for="v in values" :key="v" :title="v"><input type="checkbox" :checked="picked.includes(v)" @change="togglePick(v, $event.target.checked)"> {{ short(v) }}</label>
          </div>
        </details>
        <span v-if="family.thinned" class="rb-note muted">showing {{ family.curves.length }} of {{ family.total }}</span>
      </span>
      <span v-for="axis in slices" :key="axis.key" class="rb-group">
        <span class="rb-label">slice:</span>
        <select :value="axis.key" @change="$emit('slice-axis', axis.key, $event.target.value)" :aria-label="'Slice axis ' + axis.label + ' of ' + label"
                title="Slice: the axis held at one value; choose the family axis to swap">
          <option v-for="[key, name] in sliceItems(axis)" :key="key" :value="key">{{ name }}</option>
        </select>
        <button type="button" class="rb-step" :disabled="at(axis) <= 0" @click="$emit('step', axis.key, -1)" :title="'Previous ' + axis.label + ' value'" :aria-label="'Previous ' + axis.label + ' value'">‹</button>
        <span class="rb-value" :title="axis.label + ' = ' + roles.slices[axis.key]">{{ short(roles.slices[axis.key]) }}</span>
        <button type="button" class="rb-step" :disabled="at(axis) >= axis.values.length - 1" @click="$emit('step', axis.key, 1)" :title="'Next ' + axis.label + ' value'" :aria-label="'Next ' + axis.label + ' value'">›</button>
      </span>
    </div>`,
};

// Route a pointer's events to `el` while it is pressed (a pointer that is no longer down cannot be captured).
function capture(el, pointerId) {
  try { el.setPointerCapture(pointerId); } catch { /* moves still reach the window while the pointer is over the page */ }
}

// A stable Vue key for a node: a leaf's id (an area's or a pane's), or for a split the id of its first leaf.
const nodeKey = (node) => (node.type !== "split" ? node.id : `split:${leaves(node)[0].id}`);

// One node of the layout tree: a split as a flex row or column of its children with dividers
// between them, or an area as its stack of tiles. The tile markup comes from the Workspace through
// the `tile` slot ({ tile, area, index }); the Workspace is injected as `ws` for dragging state.
const SplitView = {
  name: "SplitView",
  props: { node: { type: Object, required: true } },
  inject: ["ws"],
  methods: { nodeKey },
  template: `
    <div v-if="node.type === 'split'" class="split part" :class="node.dir">
      <template v-for="(child, i) in node.children" :key="nodeKey(child)">
        <div v-if="i > 0" class="split-divider" :class="[node.dir, { drag: ws.resizing === nodeKey(node) + ':' + (i - 1) }]"
             @pointerdown.prevent="ws.startResize(node.sizes, i - 1, $event, node.dir, nodeKey(node) + ':' + (i - 1))"></div>
        <SplitView :node="child" :style="{ flex: node.sizes[i] + ' 1 0px' }">
          <template #tile="props"><slot name="tile" v-bind="props"></slot></template>
        </SplitView>
      </template>
    </div>
    <div v-else class="area part" :data-area="node.id">
      <template v-for="(tile, i) in node.tiles" :key="tile.id">
        <div v-if="ws.gapAt(node, i)" class="drop-gap"></div>
        <div v-if="i > 0" class="tile-divider" :class="{ drag: ws.resizing === node.id + ':' + (i - 1) }"
             @pointerdown.prevent="ws.startResize(node.sizes, i - 1, $event, 'column', node.id + ':' + (i - 1))"></div>
        <article class="tile" :class="[{ moving: ws.isMoving(tile) }, ws.traceTargetClass(tile)]" :data-tile="tile.id" :style="{ flex: node.sizes[i] + ' 1 0px' }">
          <slot name="tile" :tile="tile" :area="node" :index="i"></slot>
        </article>
      </template>
      <div v-if="ws.gapAt(node, node.tiles.length)" class="drop-gap"></div>
    </div>`,
};
SplitView.components = { SplitView };

// One node of the pane tree: a split as a flex row or column of its children with dividers between
// them (resized as a tab's splits are, with the pane minimums), or a pane as its tab strip above an
// empty body. The Workspace renders every tab's body once and teleports it into its pane's body
// (see the Workspace), so moving a tab to another pane moves its DOM and does not remount it. Each
// pane registers its body and its strip with the Workspace, injected as `ws`, which also holds the
// tab drag state. A press anywhere in a pane (the capture phase, so the press still reaches what
// it is on) makes the pane active.
const PaneView = {
  name: "PaneView",
  components: { Icon, Menu },
  props: { node: { type: Object, required: true } },
  inject: ["ws"],
  methods: { nodeKey },
  template: `
    <div v-if="node.type === 'split'" class="split part pane-split" :class="node.dir">
      <template v-for="(child, i) in node.children" :key="nodeKey(child)">
        <div v-if="i > 0" class="split-divider pane-divider" :class="[node.dir, { drag: ws.resizing === nodeKey(node) + ':' + (i - 1) }]"
             @pointerdown.prevent="ws.startResize(node.sizes, i - 1, $event, node.dir, nodeKey(node) + ':' + (i - 1), true)"></div>
        <PaneView :node="child" :style="{ flex: node.sizes[i] + ' 1 0px' }"/>
      </template>
    </div>
    <section v-else class="pane part" :class="{ active: ws.layout.activePane === node.id }" :data-pane="node.id" @pointerdown.capture="ws.pressPane(node)">
      <div class="ws-strip">
        <div class="ws-tabs" :ref="(el) => ws.observeStrip(node.id, el)" :data-strip="node.id" role="tablist" aria-label="Study tabs">
          <button v-for="id in node.tabs" :key="id" type="button" role="tab" class="ws-tab" :data-tab="id"
                  :class="{ active: id === node.active, moving: ws.tabDrag && ws.tabDrag.active && ws.tabDrag.id === id }" :aria-selected="String(id === node.active)"
                  :title="ws.tabName(id) + ' · ' + ws.tabType(id) + ': drag to reorder or to another pane'" @pointerdown="ws.pressTab(id, $event)"
                  @keydown.enter.prevent="ws.pickTab(id)" @keydown.space.prevent="ws.pickTab(id)">
            <span v-if="ws.STATUS_ICON[ws.tabStatus(id)]" class="status" :class="ws.tabStatus(id)" :title="ws.tabStatus(id)"><Icon :name="ws.STATUS_ICON[ws.tabStatus(id)]"/></span>
            <span class="label">{{ ws.tabName(id) }}<span class="type"> · {{ ws.tabType(id) }}</span></span>
          </button>
          <div v-if="ws.tabDrag && ws.tabDrag.active && ws.tabDrag.bar && ws.tabDrag.bar.pane === node.id" class="tab-insert" :style="{ left: ws.tabDrag.bar.x + 'px' }"></div>
        </div>
        <select v-if="node.active" :value="''" data-action="add_tile" :disabled="!ws.addable(node.active).length" @change="ws.act('add_tile', node.active, ws.addArgs($event, node.active))" :aria-label="'Add tile to ' + ws.tabName(node.active)"
                :title="ws.addable(node.active).length ? 'Add a tile of ' + ws.tabName(node.active) : 'Every tile of ' + ws.tabName(node.active) + ' is shown'">
          <option value="" disabled selected>+ Add tile&hellip;</option>
          <option v-for="a in ws.addable(node.active)" :key="a.key" :value="a.key">{{ a.label }}</option>
        </select>
        <Menu class="split-menu" icon="splitscreen_right" :items="ws.splitItems(node)" :disabled="ws.splitItems(node).every(([, , opts]) => opts.disabled)"
              title="Split: move the active tab into a new pane" label="Split pane" @select="ws.splitPane(node, $event)" />
      </div>
      <div class="ws-body pane-body" :data-pane-body="node.id" :ref="(el) => ws.setPaneEl(node.id, el)">
        <div v-if="!node.tabs.length" class="empty ws-empty">Add a study to show its results here.</div>
      </div>
    </section>`,
};
PaneView.components.PaneView = PaneView;

export const Workspace = {
  components: { WaveformPlot, SweepRoleBar, Icon, Menu, TraceList, TracesMenu, SplitView, PaneView },
  props: {
    layout: { type: Object, required: true },
    studies: { type: Array, required: true },
    statuses: { type: Object, required: true },
    results: { type: Object, required: true },
    // The study selected in the app's list: its tab is the active pane's active one (see follow).
    selected: { type: String, default: null },
    running: { type: Boolean, default: false },
    // The page's action dispatcher: (name, target, params) -> a promise (see actions.js). Every control
    // that does what a catalogue action does calls it.
    dispatch: { type: Function, default: null },
  },
  // activate: a tab was pressed, a pane was pressed or a tab was dropped (the app selects the study
  // of the active pane's active tab).
  emits: ["activate"],
  provide() { return { ws: this, act: (name, target, params) => this.act(name, target, params) }; },
  // None of this is saved, so a reload starts each group unset with its cursors off.
  // views: x-group id -> { x: [min, max] | null, hover: t | null, hot: cursor name | null (the cursor under the
  //        pointer in any tile of the group), cursors: { shown, x1, x2 } | null, dragging: "x1" | "x2" | null }.
  // fits: tile id -> count of Fit button presses, passed down so the tile also refits its voltage axis.
  // notices: tile id -> an export error to show in the tile.
  // barHeights: tile id -> the height of its side bar, to fold the controls that do not fit into "…".
  // axisNeeds: tile id -> { left, right }, the widths in px its value-axis labels need (0: no axis on that side).
  // resizing: the key of the divider being dragged ("<node key>:<index>"), or "".
  // drag: the tile being dragged, or null: { tileId, label, active (moved far enough), x, y (pointer),
  //       place (the offered place under the pointer, or null), overlay ({ left, top, width, height } in
  //       px within the workspace body, where a new area would go, or null) }.
  // traceDrag: the trace chip being dragged, or null: { tileId, study, probe, kind, label, colour,
  //       active (moved far enough), x, y (pointer), targets (ids of the tiles that accept it), over
  //       (the target under the pointer, or null) }.
  // ycursors: tile id -> { shown, y1, y2, unit } (y1 and y2 are null until the plot places them on
  //       the selected trace's axis, whose unit is `unit`).
  // tabDrag: the tab being dragged, or null: { id, active (moved far enough), x, y (pointer), place
  //       (the offered place under the pointer, or null), bar ({ pane, x }: the insertion bar's pane
  //       and its x within that strip's content, or null), overlay (as for drag, or null) }.
  // paneEls: pane id -> its body element, where its tabs' bodies are teleported (see targetOf).
  // ready: the panes are mounted, so the tab bodies have somewhere to go.
  // Views and Y cursors of every tab are kept here, and every tab's tiles stay mounted (tabs not
  // active in their pane are hidden with v-show), so a tab shows its zoom, cursors and plots as it
  // was left, also after it moves to another pane.
  data() {
    return {
      resizing: "", views: {}, ycursors: {}, fits: {}, notices: {}, axisNeeds: {}, barHeights: {}, drag: null, traceDrag: null, tabDrag: null,
      paneEls: {}, ready: false,
      // A family tile's selected curve: tile id -> its family value (text); and the curve under the
      // pointer (in the plot or on its legend chip): tile id -> family value, or absent.
      curves: {},
      // The UI's colour theme, which picks the clipped part of the family gradient.
      theme: window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light",
      // The tile whose settings are open, or null: { tileId, left, top, ohms (the impedance as typed), bad (it is not a positive number) }.
      settings: null,
      // The tile whose traces panel was just opened by the user: its filter field takes focus.
      focusPanel: null,
    };
  },
  computed: {
    panes() { return allPanes(this.layout.panes); },
    // The active pane's active tab: the study the list selects.
    activeTab() { return activeTabOf(this.layout); },
    // Each tab's pane id, and the tabs that are shown (each pane's active tab).
    paneIdOf() { return Object.fromEntries(this.panes.flatMap((pane) => pane.tabs.map((id) => [id, pane.id]))); },
    shownTabs() { return new Set(this.panes.map((pane) => pane.active).filter((id) => id !== null)); },
    // Changes when any pane's tabs or active tab change.
    tabsKey() { return this.panes.map((pane) => `${pane.id}:${pane.active}:${pane.tabs.join(",")}`).join("|"); },
    // The tab bodies, in a fixed order, so reordering or moving tabs does not reorder their teleports.
    bodies() { return Object.keys(this.layout.trees); },
    tiles() { return Object.values(this.layout.trees).flatMap(allTiles); },
    // Each tab's group labels, numbered within the tab, and all of them by group id (group ids are unique).
    tabLabels() { return Object.fromEntries(Object.entries(this.layout.trees).map(([id, root]) => [id, groupLabels(root)])); },
    labels() { return Object.assign({}, ...Object.values(this.tabLabels)); },
    // The group state keys of the sweep plot tiles (by x-group, x axis and scale).
    opViewKeys() { return this.tiles.filter((tile) => this.isOpTile(tile)).map((tile) => this.viewKey(tile)).join("\n"); },
  },
  watch: {
    // Every group gets its view before the tiles that use it render.
    labels: {
      immediate: true,
      handler(labels) {
        for (const group of Object.keys(labels)) {
          if (!this.views[group]) this.views[group] = { x: null, hover: null, hot: null, cursors: null, dragging: null };
        }
      },
    },
    opViewKeys: {
      immediate: true,
      handler(keys) {
        for (const key of keys ? keys.split("\n") : []) {
          if (!this.views[key]) this.views[key] = { x: null, hover: null, hot: null, cursors: null, dragging: null };
        }
      },
    },
    // The selected study's tab is active in its pane, and that pane active, also once a new study's tab exists.
    selected: { immediate: true, handler() { this.follow(); } },
    layout() { this.follow(); },
    // Each pane's active tab is scrolled into view in its strip; panes that are gone are forgotten.
    tabsKey() {
      this.follow();
      nextTick(() => { for (const pane of this.panes) if (pane.active) this.revealTab(pane.active); });
      const ids = new Set(this.panes.map((pane) => pane.id));
      for (const id of Object.keys(this.paneEls)) if (!ids.has(id)) delete this.paneEls[id];
    },
  },
  created() {
    this.pointResults = new Map(); // run id -> a sweep point's run result, made once so plots don't refetch
    this.themeQuery = window.matchMedia("(prefers-color-scheme: dark)");
    this.onTheme = () => { this.theme = this.themeQuery.matches ? "dark" : "light"; };
    this.themeQuery.addEventListener("change", this.onTheme);
    this.plots = {};
    this.bars = {};
    this.strips = {};
    this.lastTargets = {};
    this.tabGeom = null;
    this.tabSpeed = 0;
    this.tabFrame = 0;
    this.barObserver = new ResizeObserver((entries) => {
      // A bar in a hidden tab measures 0: it keeps the height it had when last shown.
      for (const entry of entries) if (entry.target.clientHeight > 0) this.barHeights[entry.target.dataset.tile] = entry.target.clientHeight;
    });
    // Each pane's active tab stays in view when its strip is resized.
    this.stripObserver = new ResizeObserver((entries) => {
      if (this.tabDrag) return;
      for (const entry of entries) {
        const pane = this.panes.find((p) => p.id === entry.target.dataset.strip);
        if (pane && pane.active) this.revealTab(pane.active);
      }
    });
  },
  // The panes' bodies are registered by now (refs are set before mounted hooks run).
  mounted() { this.ready = true; },
  beforeUnmount() { this.themeQuery.removeEventListener("change", this.onTheme); this.barObserver.disconnect(); this.stripObserver.disconnect(); this.endDrag(); this.endTraceDrag(); this.endTabDrag(); this.closeSettings(); },
  methods: {
    studyById(id) { return this.studies.find((s) => s.id === id); },
    studyOf(tile) { return this.studyById(tile.study); },
    // The selected study's tab becomes active in whichever pane holds it, and that pane active.
    follow() { if (this.selected) showTab(this.layout, this.selected); },
    activate(id) { this.$emit("activate", id); },
    // A tab activated from its strip (a press released without dragging, Enter or Space): set
    // directly, as the selection may already be that study, then the list follows.
    pickTab(id) { showTab(this.layout, id); this.activate(id); },
    // A press anywhere in a pane that is not active makes it active and selects its active tab's
    // study. The press is not stopped, so it still acts on the control or chart it is on.
    pressPane(pane) {
      if (this.layout.activePane === pane.id) return;
      this.layout.activePane = pane.id;
      if (pane.active) this.activate(pane.active);
    },
    tabEl(id) { return this.$el ? this.$el.querySelector(`.ws-tab[data-tab="${CSS.escape(id)}"]`) : null; },
    revealTab(id) { const el = this.tabEl(id); if (el) el.scrollIntoView({ inline: "nearest", block: "nearest" }); },
    // A pane's strip, registered by the pane and observed for resizes (a release only forgets a
    // strip that is really gone, as for side bars).
    observeStrip(paneId, el) {
      const old = this.strips[paneId];
      if (old === el) return;
      if (el) {
        if (old) this.stripObserver.unobserve(old);
        this.strips[paneId] = el;
        this.stripObserver.observe(el);
        return;
      }
      nextTick(() => {
        const strip = this.strips[paneId];
        if (strip && !strip.isConnected) { this.stripObserver.unobserve(strip); delete this.strips[paneId]; }
      });
    },
    // A pane's body element, registered by the pane. A pane rendered anew (when it moves under a new
    // split) registers its new element, and the tab bodies teleported into it follow. A release is
    // ignored: the entry is replaced by the new element, or forgotten once the pane is gone.
    setPaneEl(paneId, el) { if (el && this.paneEls[paneId] !== el) this.paneEls[paneId] = markRaw(el); },
    // Where tab `id`'s body is teleported: its pane's body. A tab just moved into a new pane stays
    // where it was until that pane has rendered and registered its body, then moves there.
    targetOf(id) {
      const el = this.paneEls[this.paneIdOf[id]];
      if (el) this.lastTargets[id] = el;
      return el || this.lastTargets[id] || null;
    },
    tabName(id) { const study = this.studyById(id); return study ? study.name || "Untitled" : ""; },
    tabType(id) { const study = this.studyById(id); return study ? study.type : ""; },
    tabStatus(id) { return this.statuses[id] || "idle"; },
    canRun(id) { const study = this.studyById(id); return Boolean(study && RUNNABLE_TYPES.includes(study.type)); },
    canSweep(id) { const study = this.studyById(id); return Boolean(study && activeAxes(study.sweep).length); },
    tileTitle(tile) { return tileTitleOf(tile, this.studyOf(tile)); },
    // The tile's name in control labels: the probe for a waveform tile, the study's name for a values tile.
    tileName(tile) { return tileNameOf(tile, this.studyOf(tile)); },
    statusOf(tile) { return this.statuses[tile.study] || "idle"; },
    resultOf(tile) {
      const result = this.results[tile.study];
      if (tile.kind !== "waveform" || !result || !result.sweep || this.isOpTile(tile)) return result;
      if (!this.sweepTile(tile)) return this.pointResult(tile.study, null);
      if (this.familyOf(tile)) return this.pointResult(tile.study, this.tilePoint(tile), "No point at these slice values has finished ok.");
      return this.pointResult(tile.study, this.tilePoint(tile), "The point at these slice values has not run.");
    },
    // --- sweeps ---
    sweepOf(id) { const result = this.results[id]; return result && result.sweep ? result.sweep : null; },
    // The study as its latest result ran it (parsed from ranWith, which is canonical JSON), or null.
    ranStudyOf(id) {
      const result = this.results[id];
      if (!result || !result.ranWith) return null;
      const cache = this.ranCache || (this.ranCache = new Map());
      if (!cache.has(result.ranWith)) {
        let parsed = null;
        try { parsed = JSON.parse(result.ranWith); } catch { parsed = null; }
        cache.set(result.ranWith, parsed);
      }
      return cache.get(result.ranWith);
    },
    // The axes of a tran or ac study's latest sweep as it ran, with the values its finished points
    // have (see family.js); [] when it is not such a sweep or no point has finished.
    // Resolves a sweep column to its display name: the in-memory config's label first (so edits show
    // at once), then the label it ran with, else the column name.
    nameOfFor(id) { return displayNames(this.studyById(id), this.ranStudyOf(id)); },
    sweepAxesOf(id) {
      const result = this.results[id];
      const sweep = this.sweepOf(id);
      if (!sweep || !SWEPT_TYPES.includes(result.type) || !sweep.results.length) return [];
      const nameOf = this.nameOfFor(id);
      const ran = this.ranStudyOf(id);
      const names = JSON.stringify([...new Set(sweep.results[0] ? Object.keys(sweep.results[0].values || {}) : [])].map(nameOf));
      const key = `${sweep.sweep_id}|${sweep.results.length}|${result.ranWith || ""}|${names}`;
      const cache = this.axesCache || (this.axesCache = new Map());
      let axes = cache.get(key);
      if (!axes) {
        axes = sweepAxes(ran, sweep.results, nameOf);
        cache.set(key, axes);
        if (cache.size > 64) cache.delete(cache.keys().next().value);
      }
      return axes;
    },
    // Whether a waveform tile of a tran or ac study plots a sweep, and so shows the role bar.
    sweepTile(tile) {
      const result = this.results[tile.study];
      return tile.kind === "waveform" && Boolean(result) && FAMILY_TYPES.includes(result.type) && this.sweepAxesOf(tile.study).length > 0;
    },
    // A sweep plot tile: a waveform tile of an op study (see opView).
    isOpTile(tile) { const study = this.studyOf(tile); return tile.kind === "waveform" && Boolean(study) && study.type === "op"; },
    // A sweep plot tile whose study's latest result is a sweep with a finished point: it shows its role bar.
    opTile(tile) { return this.isOpTile(tile) && this.sweepAxesOf(tile.study).length > 0; },
    // A tile's roles: { family, slices }, and for a sweep plot tile its x axis too.
    rolesOf(tile) {
      const axes = this.sweepAxesOf(tile.study);
      return this.isOpTile(tile) ? resolveXRoles(axes, tile.sweep) : resolveRoles(axes, tile.sweep);
    },
    // The axes a tile's family menu and slices work on: every axis, or for a sweep plot tile every axis but x.
    familyAxesOf(tile) {
      const axes = this.sweepAxesOf(tile.study);
      return this.isOpTile(tile) ? otherAxes(axes, this.rolesOf(tile)) : axes;
    },
    // A sweep plot tile's x axis and its scale (see family.js).
    xAxisOf(tile) { const key = this.rolesOf(tile).x; return this.sweepAxesOf(tile.study).find((a) => a.key === key) || null; },
    xScaleOf(tile) { return resolveScale(this.xAxisOf(tile), tile.sweep); },
    // The key of the group state (x range, cursors, hover) a tile shares: its x-group's; for a sweep
    // plot tile, its x-group's for its x axis and scale, so only tiles plotting the same x share them.
    viewKey(tile) { return this.isOpTile(tile) ? `${tile.group}|${this.rolesOf(tile).x || ""}|${this.xScaleOf(tile)}` : tile.group; },
    // A sweep plot tile's data: { sweepId, axes, roles, xAxis, scale, scales (offered), order (the x
    // values in plot order), labels (shortened), x (their positions), curves (series key -> one value
    // per x, null for a gap), present (trace key -> whether any finished point has that probe),
    // family (as familyOf, or null) }; null when the tile has no sweep to plot. Made once per state.
    opView(tile) {
      if (!this.opTile(tile)) return null;
      const axes = this.sweepAxesOf(tile.study);
      const sweep = this.sweepOf(tile.study);
      const roles = this.rolesOf(tile);
      const xAxis = axes.find((a) => a.key === roles.x);
      const scale = resolveScale(xAxis, tile.sweep);
      const trace = selectedTrace(tile);
      const want = (this.curves || {})[tile.id];
      const theme = this.theme || "light";
      const key = [sweep.sweep_id, sweep.results.length, sweep.state, JSON.stringify(tile.sweep || {}), tile.traces.map(traceKey).join(","), trace ? traceKey(trace) : "", want, theme].join("|");
      const cache = this.opCache || (this.opCache = new Map());
      const hit = cache.get(tile.id);
      if (hit && hit.key === key) return hit.view;
      const axis = roles.family === null ? null : axes.find((a) => a.key === roles.family);
      let family = null;
      let series;
      let made;
      if (axis && trace) {
        const shown = shownFamily(axis.values, tile.sweep && tile.sweep.subset);
        const values = shown.indices.map((i) => axis.values[i]);
        series = values.map((value, i) => ({ key: `v${i}`, probe: trace.probe, kind: trace.kind, family: value }));
        const built = xyCurves(axes, sweep.results, roles, scale, series);
        made = built;
        const scheme = schemeOf(tile.sweep, axis);
        const curves = values.map((value, rank) => {
          const ok = built.curves[rank].values.some((v) => v !== null);
          const points = built.points.flat().filter((p) => valueText(axis, p) === value);
          const failed = points.find((p) => p.status !== "ok");
          const status = ok ? "ok" : points.length ? "error" : "pending";
          const error = status !== "error" ? "" : failed ? failed.error || "The point failed." : `${traceLabel(trace)} is not in these points.`;
          return { value, rank, point: null, status, error, style: curveStyle(rank, values.length, scheme, theme) };
        });
        const okCurves = curves.filter((c) => c.status === "ok");
        const selected = okCurves.find((c) => c.value === want) || okCurves[0] || null;
        family = { sweepId: sweep.sweep_id, axes, roles, axis, curves, selected: selected ? selected.value : null,
          thinned: shown.thinned, total: shown.total, scheme, running: sweep.state === "running", theme };
      } else {
        series = tile.traces.map((t) => ({ key: traceKey(t), probe: t.probe, kind: t.kind }));
        made = xyCurves(axes, sweep.results, roles, scale, series);
      }
      const present = Object.fromEntries(tile.traces.map((t) => [traceKey(t), sweep.results.some((p) => probeAt(p, t.probe, t.kind) !== null)]));
      const view = { sweepId: sweep.sweep_id, axes, roles, xAxis, scale, scales: scaleOptions(xAxis), order: made.order, labels: made.order.map(shortValue),
        x: made.x, curves: Object.fromEntries(made.curves.map((c) => [c.key, c.values])), present, family, series };
      cache.set(tile.id, { key, view });
      return view;
    },
    // Whether a sweep plot tile draws anything at its slice values.
    opDrawn(tile) {
      const view = this.opView(tile);
      if (!view) return false;
      const keys = view.family ? view.family.curves.map((c, i) => (c.status === "ok" ? `v${i}` : null)).filter(Boolean)
        : tile.traces.filter((t) => !t.hidden).map(traceKey);
      return keys.some((k) => (view.curves[k] || []).some((v) => v !== null));
    },
    // A family tile's view: { sweepId, axes, roles, axis (the family axis), curves, selected (the
    // selected curve's value), thinned, total, scheme, running }; null for a tile with family none or
    // not plotting a sweep. Each curve: { value, rank, point (its finished entry, or null), status
    // (ok, error or pending), error, style (see curveStyle) }.
    familyOf(tile) {
      if (this.isOpTile(tile)) { const view = this.opView(tile); return view ? view.family : null; }
      if (!this.sweepTile(tile)) return null;
      const axes = this.sweepAxesOf(tile.study);
      const roles = resolveRoles(axes, tile.sweep);
      if (roles.family === null) return null;
      const axis = axes.find((a) => a.key === roles.family);
      const sweep = this.sweepOf(tile.study);
      const shown = shownFamily(axis.values, tile.sweep && tile.sweep.subset);
      const scheme = schemeOf(tile.sweep, axis);
      const count = shown.indices.length;
      const curves = shown.indices.map((i, rank) => {
        const value = axis.values[i];
        const point = pointAt(axes, sweep.results, roles, value);
        const status = !point ? "pending" : point.status === "ok" && point.run_id ? "ok" : "error";
        return { value, rank, point, status, error: point && point.error ? point.error : "", style: curveStyle(rank, count, scheme, this.theme || "light") };
      });
      const want = (this.curves || {})[tile.id];
      const ok = curves.filter((c) => c.status === "ok");
      const selected = ok.find((c) => c.value === want) || ok[0] || null;
      return { sweepId: sweep.sweep_id, axes, roles, axis, curves, selected: selected ? selected.value : null,
        thinned: shown.thinned, total: shown.total, scheme, running: sweep.state === "running", theme: this.theme || "light" };
    },
    // The finished point a sweep tile plots (family none: the point at its slice values) or measures
    // (a family: the selected curve's point); null when there is none.
    tilePoint(tile) {
      if (!this.sweepTile(tile)) return null;
      const family = this.familyOf(tile);
      if (family) {
        const curve = family.curves.find((c) => c.value === family.selected);
        return curve ? curve.point : null;
      }
      return pointAt(this.sweepAxesOf(tile.study), this.sweepOf(tile.study).results, this.rolesOf(tile), null);
    },
    // A finished ok point as an ordinary run result (made once per run, so plots do not refetch); a
    // failed point as its error; while the sweep runs, the sweep's own result; else `missing` as an error.
    pointResult(id, point, missing = "") {
      const result = this.results[id];
      if (point && point.status === "ok" && point.run_id) {
        let made = this.pointResults.get(point.run_id);
        if (!made) {
          const { values, status, error, point: number, ...summary } = point;
          made = { ...summary, id: result.id, name: result.name, type: result.type, status: "ok" };
          this.pointResults.set(point.run_id, made);
        }
        return made;
      }
      if (point) return { id: result.id, name: result.name, type: result.type, status: "error", error: point.error || "The point failed." };
      if (result.sweep.state === "running") return result;
      return { id: result.id, name: result.name, type: result.type, status: "error", error: missing || result.error || "No point of the sweep succeeded." };
    },
    // A point's label, e.g. "point 4: R1=2k, C1=0.562"; long values are shortened unless `full`.
    pointText(point, full = false) {
      const show = full ? String : shortValue;
      return `point ${point.point}: ` + Object.entries(point.values).map(([k, v]) => `${k}=${show(v)}`).join(", ");
    },
    // A sweep tile's head label: its slice values (a family), or the point it plots (family none).
    // Long values are shortened unless `full` (for tooltips and exports).
    pointLabel(tile, full = false) {
      const op = this.opTile(tile);
      if (!op && !this.sweepTile(tile)) return "";
      const axes = this.sweepAxesOf(tile.study);
      const roles = this.rolesOf(tile);
      const show = full ? String : shortValue;
      const slices = axes.filter((a) => a.key in roles.slices).map((a) => `${a.label}=${show(roles.slices[a.key])}`).join(", ");
      // A sweep plot tile names its slice values whether or not it has a family.
      if (op || roles.family !== null) return slices;
      const point = this.tilePoint(tile);
      return point ? this.pointText(point, full) : slices;
    },
    // --- the role bar ---
    selectedValue(tile) { const family = this.familyOf(tile); return family ? family.selected : null; },
    chooseFamily(tile, key) {
      const { stored, selected } = setFamily(tile.sweep, this.familyAxesOf(tile), key === "" ? null : key, this.selectedValue(tile));
      tile.sweep = stored;
      if (selected !== null) this.curves[tile.id] = selected;
    },
    chooseSliceAxis(tile, sliceKey, toKey) {
      const { stored, selected } = setSliceAxis(tile.sweep, this.familyAxesOf(tile), sliceKey, toKey, this.selectedValue(tile));
      tile.sweep = stored;
      if (selected !== null) this.curves[tile.id] = selected;
    },
    // A sweep plot tile's x axis and scale; choosing an axis with another role swaps the two.
    chooseX(tile, key) { tile.sweep = setXRole(tile.sweep, this.sweepAxesOf(tile.study), key); },
    chooseScale(tile, scale) { tile.sweep = { ...(tile.sweep || {}), scale }; },
    // Move slice `key` by `delta` values (no wrapping).
    stepSlice(tile, key, delta) {
      const axis = this.sweepAxesOf(tile.study).find((a) => a.key === key);
      if (!axis) return;
      const at = axis.values.indexOf(this.rolesOf(tile).slices[key]);
      const next = axis.values[at + delta];
      if (next !== undefined) this.setSliceValue(tile, key, next);
    },
    // Set slice `key` of the tile, and of every other tile of its x-group with `key` as a slice.
    setSliceValue(tile, key, value) {
      tile.sweep = setSlice(tile.sweep, key, value);
      for (const other of this.tiles) {
        if (other === tile || other.kind !== "waveform" || other.group !== tile.group || other.study !== tile.study) continue;
        if (key in this.rolesOf(other).slices) other.sweep = setSlice(other.sweep, key, value);
      }
    },
    setSubset(tile, subset) { tile.sweep = { ...(tile.sweep || {}), subset }; },
    setScheme(tile, colours) { tile.sweep = { ...(tile.sweep || {}), colours }; },
    pickCurve(tile, value) { if (value !== null && value !== undefined) this.curves[tile.id] = value; },
    sweepColumnName(id, column) { return this.nameOfFor(id)(column); },
    sweepColumns(id) { const first = this.sweepOf(id).results[0]; return first ? Object.keys(first.values) : []; },
    // An op sweep's probe columns: [kind, name, label], from the study's probes.
    sweepProbes(id) {
      const study = this.studyById(id);
      if (!study || study.type !== "op") return [];
      return probeItems(study).map(({ probe, kind }) => [kind, probe, probeLabel(probe, kind)]);
    },
    probeValue(point, kind, name) {
      const byName = (point.probes && point.probes[kind]) || {};
      const key = Object.keys(byName).find((k) => k.toLowerCase() === name.toLowerCase());
      return key === undefined ? "" : siFormat(byName[key], UNIT[kind], 6);
    },
    // The study has changed since its latest sweep ran (unsaved edits included).
    sweepStale(id) {
      const result = this.results[id];
      const study = this.studyById(id);
      return Boolean(result && result.sweep && result.ranWith && study && ranWithIsStale(result.ranWith, study));
    },
    sweepRunning(id) { const sweep = this.sweepOf(id); return Boolean(sweep && sweep.state === "running"); },
    sweepFiles(tile) {
      const study = this.studyOf(tile);
      return SWEEP_FILES.filter(([kind]) => kind !== "csv" || (study && study.type === "op"));
    },
    canDownload(tile) { const sweep = this.sweepOf(tile.study); return Boolean(sweep && sweep.state !== "running" && sweep.results.length); },
    async downloadSweep(tile, kind) {
      const sweep = this.sweepOf(tile.study);
      if (!kind || !sweep) return;
      delete this.notices[tile.id];
      try {
        const response = await fetch(`/api/sweeps/${sweep.sweep_id}/files/${kind}`);
        if (!response.ok) {
          const data = await response.json().catch(() => ({}));
          throw new Error(data.error || response.statusText);
        }
        const match = /filename="([^"]+)"/.exec(response.headers.get("Content-Disposition") || "");
        download(await response.blob(), match ? match[1] : `sweep.${kind}`);
      } catch (error) {
        this.notices[tile.id] = `Download failed: ${error.message}`;
      }
    },
    move(area, index, delta) { moveTile(area, index, delta); },
    close(tile, area, index) { this.layout.trees[tile.study] = closeTile(this.layout.trees[tile.study], area, index); },
    // Carry out a catalogue action (see actions.js); null params mean the control has nothing to do.
    act(name, target, params) { return this.dispatch ? this.dispatch(name, target, params) : undefined; },
    // A tab's tiles that are not shown: its values tile for an op study, for a tran study each probe
    // that no waveform tile in the tab shows as a trace. Each pane's + Add tile… lists its active tab's.
    addable(id) {
      const study = this.studyById(id);
      if (!study) return [];
      const root = this.layout.trees[study.id];
      const values = findTile(root, study.id) ? [] : [{ key: "values", study: study.id, label: "Values" }];
      // An op study's probes are offered as sweep plots while it sweeps or its latest result is a sweep.
      if (study.type === "op") {
        if (!activeAxes(study.sweep).length && !this.sweepOf(study.id)) return values;
        return values.concat(probeItems(study).filter(({ probe, kind }) => !findWaveformTile(root, study.id, probe, kind))
          .map(({ probe, kind }) => ({ key: `${kind}:${probe}`, study: study.id, probe, kind, label: `${probeLabel(probe, kind)} (sweep plot)` })));
      }
      if (study.type !== "tran" && study.type !== "ac") return [];
      return (activeAxes(study.sweep).length ? values : []).concat(probeItems(study).filter(({ probe, kind }) => !findWaveformTile(root, study.id, probe, kind))
        .map(({ probe, kind }) => ({ key: `${kind}:${probe}`, study: study.id, probe, kind, label: probeLabel(probe, kind) })));
    },
    // The add_tile parameters for the entry chosen in a pane's "+ Add tile…" list (which is reset), or null.
    addArgs(event, id) {
      const entry = this.addable(id).find((a) => a.key === event.target.value);
      event.target.value = "";
      if (!entry) return null;
      return entry.probe === undefined ? { kind: "values" } : { kind: "waveform", traces: [{ probe: entry.probe, kind: entry.kind }] };
    },
    // The split menu's items for a pane: Split right and Split down move its active tab into a new
    // pane beside or below it. Each is disabled while the pane has fewer than two tabs, or when that
    // split would exceed the cap.
    splitItems(pane) {
      const can = (side) => pane.tabs.length >= 2 && pane.active !== null && (() => {
        const next = applyTabDrop(this.layout, pane.active, { kind: "split", pane: pane.id, side });
        return Boolean(next && withinCap(next.panes));
      })();
      return [["right", "Split right", { disabled: !can("right") }], ["bottom", "Split down", { disabled: !can("bottom") }]];
    },
    splitPane(pane, side) {
      if (pane.tabs.length < 2 || !pane.active) return;
      const next = applyTabDrop(this.layout, pane.active, { kind: "split", pane: pane.id, side });
      if (next && withinCap(next.panes)) this.commitTabDrop(next, pane.active);
    },
    // Take the panes of a layout from applyTabDrop: the moved tab is active in its pane, that pane
    // is active, and the list selects the tab's study.
    commitTabDrop(next, id) {
      this.layout.panes = next.panes;
      this.layout.activePane = next.activePane;
      this.activate(id);
    },
    // Every waveform tile in an area draws its left value axis as wide as the widest left axis there,
    // and likewise its right axis (or an empty space that wide), so the plots in the area line up;
    // other areas keep their own widths.
    axisWidthOf(area) {
      const needs = area.tiles.filter((tile) => tile.kind === "waveform").map((tile) => this.axisNeeds[tile.id] || {});
      return { left: Math.max(0, ...needs.map((n) => n.left || 0)), right: Math.max(0, ...needs.map((n) => n.right || 0)) };
    },
    // Chart traces: select, show or hide, remove (closing the tile with its last trace) and add.
    selectTrace(tile, index) { const trace = tile.traces[index]; if (trace) tile.selected = traceKey(trace); },
    // Show or hide an AC trace's magnitude or phase (the sweep role bar's buttons).
    togglePart(tile, index, part) {
      const trace = tile.traces[index];
      if (!trace) return;
      const shown = (part === "mag" ? trace.showMag : trace.showPhase) !== false;
      this.act("show_ac_parts", tile.id, { probe: trace.probe, kind: trace.kind, [part === "mag" ? "magnitude" : "phase"]: !shown });
    },
    // A sweep tile's traces for its role bar's probe menu.
    roleTraces(tile) {
      const selected = selectedTrace(tile);
      return tile.traces.map((trace, i) => ({ i, label: traceLabel(trace), kind: trace.kind, colour: i % TRACE_COLOURS, selected: trace === selected,
        showMag: trace.showMag !== false, showPhase: trace.showPhase !== false }));
    },
    isAcStudy(study) { return isAcStudy(study); },
    // Before a trace is added to a family view it sets the family to none, as choosing none does;
    // removing a trace never changes the family.
    prepareTrace(tile) { if (this.familyOf(tile)) this.chooseFamily(tile, ""); },
    openPanel(tile) { tile.tracesPanel = true; this.focusPanel = tile.id; },
    closePanel(tile) { delete tile.tracesPanel; if (this.focusPanel === tile.id) this.focusPanel = null; },
    setX(key, range) { if (this.views[key]) this.views[key].x = range; },
    pressFit(tile) { this.fits[tile.id] = (this.fits[tile.id] || 0) + 1; },
    // Fit: the union of the time ranges of the runs the group's tiles plot.
    fitGroup(key) {
      let min = Infinity;
      let max = -Infinity;
      const add = (span) => { if (span && span[1] > span[0]) { min = Math.min(min, span[0]); max = Math.max(max, span[1]); } };
      for (const tile of this.tiles) {
        if (tile.kind !== "waveform" || this.viewKey(tile) !== key) continue;
        if (this.isOpTile(tile)) { const view = this.opView(tile); if (view) add(xySpan(view)); continue; }
        const family = this.familyOf(tile);
        if (family) {
          // A family fits the spans of its drawn curves' points.
          const type = this.results[tile.study].type;
          for (const c of family.curves) if (c.status === "ok") add(runSpan({ ...c.point, type }));
          continue;
        }
        const result = this.resultOf(tile);
        add(result && result.status === "ok" ? runSpan(result) : null);
      }
      if (max > min) this.setX(key, [min, max]);
    },
    dismiss(tile) { delete this.notices[tile.id]; },
    setHover(group, t) { if (this.views[group]) this.views[group].hover = t; },
    setHot(group, name) { if (this.views[group]) this.views[group].hot = name; },
    xShown(tile) { const view = this.views[this.viewKey(tile)]; const c = view && view.cursors; return Boolean(c && c.shown); },
    yShown(tile) { const c = this.ycursors[tile.id]; return Boolean(c && c.shown); },
    // Show or hide a group's X cursors; the first time, place them at thirds of the visible range,
    // by ratio when `tile` (the tile asking) has a log frequency axis.
    toggleX(group, tile = null) {
      const view = this.views[group];
      if (!view) return;
      if (view.cursors) view.cursors.shown = !view.cursors.shown;
      else if (view.x) {
        const log = tile && this.logAxis(tile) && view.x[0] > 0;
        let [x1, x2] = log ? logThirds(view.x) : thirds(view.x);
        // On a sweep plot's ordinal axis they sit on values.
        const xy = tile && this.isOpTile(tile) ? this.opView(tile) : null;
        if (xy && xy.scale === "ordinal") [x1, x2] = [snapOrdinal(x1, xy.x.length), snapOrdinal(x2, xy.x.length)];
        view.cursors = { shown: true, x1, x2 };
      }
    },
    logAxis(tile) {
      const study = this.studyOf(tile);
      if (this.isOpTile(tile)) return this.opTile(tile) && this.xScaleOf(tile) === "log";
      return isAcStudy(study) && acSettings(tile, study).xscale === "log";
    },
    // --- tile settings: the grid for every waveform tile, and an AC tile's units and frequency axis ---
    acOf(tile) { return acSettings(tile, this.studyOf(tile)); },
    isAcTile(tile) { return isAcStudy(this.studyOf(tile)); },
    // A log frequency axis needs a sweep that starts above 0 Hz.
    logUnavailable(tile) { const result = this.resultOf(tile); return Boolean(result && result.type === "ac" && !(result.f0 > 0)); },
    settingsTile() { return this.settings ? this.tiles.find((tile) => tile.id === this.settings.tileId) || null : null; },
    openSettings(tile, event) {
      if (this.settings && this.settings.tileId === tile.id) { this.closeSettings(); return; }
      const bar = this.bars[tile.id];
      const anchor = (event && event.currentTarget && event.currentTarget.getBoundingClientRect && event.currentTarget.getBoundingClientRect())
        || (bar ? bar.getBoundingClientRect() : { right: 0, top: 0 });
      const ohms = this.isAcTile(tile) ? String(this.acOf(tile).r) : "";
      this.settings = { tileId: tile.id, left: anchor.right + 4, top: anchor.top, ohms, bad: false };
      document.addEventListener("pointerdown", this.settingsOutside, true);
      document.addEventListener("keydown", this.settingsKey, true);
      nextTick(() => {
        const panel = this.$el && this.$el.querySelector(".tile-settings");
        if (!panel) return;
        const rect = panel.getBoundingClientRect();
        if (rect.bottom > window.innerHeight) this.settings.top = Math.max(0, window.innerHeight - rect.height - 4);
        if (rect.right > window.innerWidth) this.settings.left = Math.max(0, window.innerWidth - rect.width - 4);
        const first = panel.querySelector("select, input");
        if (first) first.focus();
      });
    },
    closeSettings() {
      document.removeEventListener("pointerdown", this.settingsOutside, true);
      document.removeEventListener("keydown", this.settingsKey, true);
      this.settings = null;
    },
    settingsOutside(event) {
      const panel = this.$el && this.$el.querySelector(".tile-settings");
      if (panel && !panel.contains(event.target) && !event.target.closest(".settings-trigger")) this.closeSettings();
    },
    settingsKey(event) { if (event.key === "Escape") { event.preventDefault(); event.stopPropagation(); this.closeSettings(); } },
    // The set_ac_units parameters for impedance text typed in the settings, or null while it cannot be read.
    ohmsArgs(text) {
      this.settings.ohms = text;
      const ohms = parseOhms(text);
      this.settings.bad = ohms === null;
      return ohms === null ? null : { reference_ohms: ohms };
    },
    setGrid(tile, on) { if (on) delete tile.grid; else tile.grid = false; },
    moveX(group, { name, value }) {
      const view = this.views[group];
      if (!view || !view.cursors) return;
      view.cursors[name] = value;
      view.dragging = name;
    },
    releaseX(group) { if (this.views[group]) this.views[group].dragging = null; },
    toggleY(tile) {
      const c = this.ycursors[tile.id];
      if (c) c.shown = !c.shown;
      else this.ycursors[tile.id] = { shown: true, y1: null, y2: null, unit: null };
    },
    moveY(tile, values) { const c = this.ycursors[tile.id]; if (c) Object.assign(c, values); },
    exportChoices(tile) {
      if (this.isOpTile(tile)) {
        const choices = [["png", "PNG"], ["csv-visible", "CSV (visible range)"], ["csv-run", "CSV (whole sweep)"]];
        if (this.xShown(tile)) choices.push(["csv-gate", "CSV (X1–X2)"]);
        return choices;
      }
      const family = this.familyOf(tile);
      if (family) {
        if (!this.familyCsv(tile, family)) return [["png", "PNG"], ["parquet", "Parquet (whole sweep)", { disabled: family.running }]];
        const choices = [["png", "PNG"], ["csv-visible", "CSV (visible range)"], ["csv-run", "CSV (whole sweep)"]];
        if (this.xShown(tile)) choices.push(["csv-gate", "CSV (X1–X2)"]);
        return choices;
      }
      const choices = [["png", "PNG"], ["csv-visible", "CSV (visible range)"], ["csv-run", isAcStudy(this.studyOf(tile)) ? "CSV (whole sweep)" : "CSV (whole run)"]];
      if (this.xShown(tile)) choices.push(["csv-gate", "CSV (X1–X2)"]);
      return choices;
    },
    // The traces an export holds: shown, and recorded by the latest run.
    exportTraces(tile) {
      if (this.isOpTile(tile)) { const view = this.opView(tile); return view ? tile.traces.filter((t) => !t.hidden && view.present[traceKey(t)]) : []; }
      const result = this.resultOf(tile);
      return tile.traces.filter((t) => !t.hidden && runProbe(result, t.probe, t.kind) !== null);
    },
    // Whether a family's shown curves can be saved as one CSV table: an ac family whose finished
    // curves have the same frequencies (the server checks the frequencies themselves).
    familyCsv(tile, family) {
      if (this.results[tile.study].type !== "ac") return false;
      const ok = family.curves.filter((c) => c.status === "ok").map((c) => c.point);
      return ok.length > 0 && ok.every((p) => p.f0 === ok[0].f0 && p.f1 === ok[0].f1 && p.points === ok[0].points);
    },
    async exportFamily(tile, family, kind) {
      const study = this.studyOf(tile);
      const plot = this.plots[tile.id];
      const trace = selectedTrace(tile);
      if (!study || !plot || !trace) return;
      delete this.notices[tile.id];
      const label = traceLabel(trace);
      const name = (ext) => exportName(study, [label, "by", family.axis.columns[0]], ext);
      try {
        if (kind === "png") {
          const slices = this.pointLabel(tile, true);
          const title = `${study.name || "Untitled"} (${study.type}) — ${label} by ${family.axis.label}${slices ? ` at ${slices}` : ""}`;
          download(await plot.png(title), name("png"));
          return;
        }
        if (kind === "parquet") { await this.downloadSweep(tile, "parquet"); return; }
        const params = new URLSearchParams({ probe: trace.probe, kind: trace.kind });
        for (const c of family.curves) if (c.status === "ok") params.append("point", String(c.point.point));
        for (const column of family.axis.columns) params.append("column", column);
        const view = this.views[this.viewKey(tile)];
        let range = null;
        if (kind === "csv-visible") range = view.x;
        if (kind === "csv-gate") { const { x1, x2 } = view.cursors; range = [Math.min(x1, x2), Math.max(x1, x2)]; }
        if (range) { params.set("f0", String(range[0])); params.set("f1", String(range[1])); }
        const response = await fetch(`/api/sweeps/${family.sweepId}/curves/csv?${params}`);
        if (!response.ok) {
          const data = await response.json().catch(() => ({}));
          throw new Error(data.error || response.statusText);
        }
        download(await response.blob(), name("csv"));
      } catch (error) {
        this.notices[tile.id] = `Export failed: ${error.message}`;
      }
    },
    // A sweep plot tile's export: the PNG as shown, or its curves as a CSV table built here.
    async exportOp(tile, kind) {
      const study = this.studyOf(tile);
      const plot = this.plots[tile.id];
      const view = this.opView(tile);
      if (!kind || !study || !plot || !view) return;
      delete this.notices[tile.id];
      const family = view.family;
      const trace = selectedTrace(tile);
      const traces = family ? (trace ? [trace] : []) : this.exportTraces(tile);
      if (!traces.length) return;
      const labels = traces.map(traceLabel);
      const parts = [...labels, "vs", view.xAxis.columns[0], ...(family ? ["by", family.axis.columns[0]] : [])];
      try {
        if (kind === "png") {
          const slices = this.pointLabel(tile, true);
          const title = `${study.name || "Untitled"} (${study.type}) — ${labels.join(", ")} vs ${view.xAxis.label}${family ? ` by ${family.axis.label}` : ""}${slices ? ` at ${slices}` : ""}`;
          download(await plot.png(title), exportName(study, parts, "png"));
          return;
        }
        const series = family
          ? family.curves.map((c, i) => ({ key: `v${i}`, probe: trace.probe, kind: trace.kind, family: c.value, name: `${traceLabel(trace)} ${family.axis.name}=${c.value}` }))
          : traces.map((t) => ({ key: traceKey(t), probe: t.probe, kind: t.kind, name: traceLabel(t) }));
        const group = this.views[this.viewKey(tile)];
        let range = null;
        if (kind === "csv-visible") range = group.x;
        if (kind === "csv-gate") range = [group.cursors.x1, group.cursors.x2];
        const text = xyCsv(view.axes, this.sweepOf(tile.study).results, view.roles, view.scale, series, range);
        download(new Blob([text], { type: "text/csv" }), exportName(study, parts, "csv"));
      } catch (error) {
        this.notices[tile.id] = `Export failed: ${error.message}`;
      }
    },
    async exportTile(tile, kind) {
      if (this.isOpTile(tile)) { await this.exportOp(tile, kind); return; }
      const family = this.familyOf(tile);
      if (family) { if (kind) await this.exportFamily(tile, family, kind); return; }
      const result = this.resultOf(tile);
      const plot = this.plots[tile.id];
      const traces = this.exportTraces(tile);
      if (!kind || !result || !result.run_id || !plot || !this.studyOf(tile) || !traces.length) return;
      delete this.notices[tile.id];
      const labels = traces.map(traceLabel);
      try {
        if (kind === "png") {
          const study = this.studyOf(tile);
          const title = `${study.name || "Untitled"} (${study.type}) — ${labels.join(", ")}`;
          download(await plot.png(title), exportName(study, labels, "png"));
          return;
        }
        const params = new URLSearchParams();
        for (const t of traces) params.append("probe", t.probe);
        if (traces.some((t) => t.kind !== traces[0].kind)) for (const t of traces) params.append("kind", t.kind);
        else params.set("kind", traces[0].kind);
        const view = this.views[this.viewKey(tile)];
        let range = null;
        if (kind === "csv-visible") range = view.x;
        if (kind === "csv-gate") { const { x1, x2 } = view.cursors; range = [Math.min(x1, x2), Math.max(x1, x2)]; }
        const [lower, upper] = result.type === "ac" ? ["f0", "f1"] : ["t0", "t1"];
        if (range) { params.set(lower, String(range[0])); params.set(upper, String(range[1])); }
        const response = await fetch(`/api/runs/${result.run_id}/csv?${params}`);
        if (!response.ok) {
          const data = await response.json().catch(() => ({}));
          throw new Error(data.error || response.statusText);
        }
        download(await response.blob(), exportName(this.studyOf(tile), labels, "csv"));
      } catch (error) {
        this.notices[tile.id] = `Export failed: ${error.message}`;
      }
    },
    // The x-groups a tile can join: those of its own tab, and a new one.
    groupChoices(tile) { return [...Object.entries(this.tabLabels[tile.study] || {}), ["new", "New group"]]; },
    // A tile moved to another area is rendered anew: the new element or plot may be registered
    // before the old one is released, so a release only forgets an entry that is really gone.
    observeBar(id, el) {
      const old = this.bars[id];
      if (old === el) return;
      if (el) {
        if (old) this.barObserver.unobserve(old);
        this.bars[id] = el;
        this.barObserver.observe(el);
        return;
      }
      nextTick(() => {
        const bar = this.bars[id];
        if (bar && !bar.isConnected) { this.barObserver.unobserve(bar); delete this.bars[id]; delete this.barHeights[id]; }
      });
    },
    setPlot(id, plot) {
      if (plot) { this.plots[id] = plot; return; }
      nextTick(() => { const kept = this.plots[id]; if (kept && kept.$.isUnmounted) delete this.plots[id]; });
    },
    barOf(tile) { return tile.kind === "values" && this.sweepOf(tile.study) ? BAR.sweepValues : BAR[tile.kind] || BAR.values; },
    // How many of the side bar's controls (in order) are shown; the rest fold into the "…" menu.
    // The grip and the status always stay.
    barFits(tile) {
      const count = this.barOf(tile).length;
      const height = this.barHeights[tile.id];
      if (height === undefined) return count;
      const room = height - BAR_PAD - BAR_GRIP - BAR_STATUS + 2;
      if (count * BAR_CONTROL <= room) return count;
      return Math.max(0, Math.floor(room / BAR_CONTROL) - 1);
    },
    shows(tile, name) { const k = this.barOf(tile).indexOf(name); return k >= 0 && k < this.barFits(tile); },
    folded(tile) { return this.barFits(tile) < this.barOf(tile).length; },
    // The "…" menu: the folded controls, in the bar's order, as menu items.
    overflowItems(tile, area, i) {
      const view = this.views[this.viewKey(tile)];
      const ok = tile.kind === "waveform" && this.waveState(tile) === "ok";
      const build = {
        group: () => this.groupChoices(tile).map(([group, label], j) => [`group:${group}`, group === "new" ? "New X-group" : `X-group ${label}`, { checked: group === tile.group, sep: j === 0 }]),
        fit: () => [["fit", "Fit", { sep: true }]],
        x: () => [["x", "X cursors", { checked: this.xShown(tile), disabled: !view || !view.x }]],
        y: () => [["y", "Y cursors", { checked: this.yShown(tile), disabled: !ok }]],
        export: () => this.exportChoices(tile).map(([kind, label, opts], j) => [`export:${kind}`, `Export ${label}`, { disabled: !this.canExport(tile) || Boolean(opts && opts.disabled), sep: j === 0 }]),
        download: () => this.sweepFiles(tile).map(([kind, label], j) => [`download:${kind}`, `Download ${label}`, { disabled: !this.canDownload(tile), sep: j === 0 }]),
        traces: () => [["traces", "Traces\u2026", { disabled: !this.studyOf(tile), sep: true }]],
        settings: () => [["settings", "Tile settings", { sep: true }]],
        up: () => [["up", "Move up", { disabled: i === 0, sep: true }]],
        down: () => [["down", "Move down", { disabled: i === area.tiles.length - 1 }]],
        close: () => [["close", "Close"]],
      };
      const items = this.barOf(tile).slice(this.barFits(tile)).flatMap((name) => build[name]());
      if (items.length) items[0][2] = { ...items[0][2], sep: false };
      return items;
    },
    overflowPick(tile, area, i, value) {
      const [action, arg] = value.split(/:(.*)/s);
      if (action === "group") this.regroup(tile, arg);
      else if (action === "fit") this.pressFit(tile);
      else if (action === "x") this.toggleX(this.viewKey(tile), tile);
      else if (action === "settings") this.openSettings(tile, null);
      else if (action === "y") this.toggleY(tile);
      else if (action === "export") this.exportTile(tile, arg);
      else if (action === "download") this.downloadSweep(tile, arg);
      else if (action === "traces") this.openPanel(tile);
      else if (action === "up") this.move(area, i, -1);
      else if (action === "down") this.move(area, i, 1);
      else if (action === "close") this.close(tile, area, i);
    },
    regroup(tile, value) {
      setTileGroup(tile, value === "new" ? null : value);
      // A tile that joins a group takes the group's slice values for the axes they share.
      const plots = (t) => this.sweepTile(t) || this.opTile(t);
      const other = this.tiles.find((t) => t !== tile && t.kind === "waveform" && t.group === tile.group && t.study === tile.study && plots(t));
      if (!other || !plots(tile)) return;
      const theirs = this.rolesOf(other).slices;
      for (const key of Object.keys(this.rolesOf(tile).slices)) if (key in theirs) tile.sweep = setSlice(tile.sweep, key, theirs[key]);
    },
    waveState(tile) {
      if (this.isOpTile(tile)) return this.opState(tile);
      const status = this.statusOf(tile);
      const result = this.resultOf(tile);
      if (status === "running" && !(this.sweepOf(tile.study) && this.tilePoint(tile))) return "running";
      if (!result) return "idle";
      if (result.status !== "ok") return "error";
      return tile.traces.some((t) => runProbe(result, t.probe, t.kind) !== null) ? "ok" : "absent";
    },
    // A sweep plot tile's state: idle, running (no point finished yet), single (the latest run was
    // not a sweep), error (it failed before any point ran), nothing (no point at the slice values
    // finished ok), absent (no finished point has its probes) or ok.
    opState(tile) {
      const result = this.results[tile.study];
      const sweep = this.sweepOf(tile.study);
      if (this.statusOf(tile) === "running" && !(sweep && sweep.results.length)) return "running";
      if (!result) return "idle";
      if (!sweep) return result.status === "ok" ? "single" : "error";
      if (!sweep.results.length) return sweep.state === "running" ? "running" : "error";
      const view = this.opView(tile);
      if (!view || !tile.traces.some((t) => view.present[traceKey(t)])) return "absent";
      return this.opDrawn(tile) ? "ok" : "nothing";
    },
    canExport(tile) {
      const family = this.familyOf(tile);
      if (family) return this.waveState(tile) === "ok" && family.curves.some((c) => c.status === "ok");
      return this.waveState(tile) === "ok" && this.exportTraces(tile).length > 0;
    },
    // Drag the divider after part `index` of a weights array (a split's children or an area's
    // tiles): pixels convert to weight using the parts' current sizes along `dir`.
    // `pane`: the divider is between panes, which keep the larger pane minimums.
    startResize(sizes, index, event, dir, key, pane = false) {
      if (event.button !== 0) return;
      const divider = event.currentTarget;
      const across = dir === "row";
      const parts = Array.from(divider.parentElement.children).filter((el) => el.matches(across ? ".part" : ".part, .tile") && !el.matches(".drop-gap"));
      const px = parts.reduce((total, el) => total + (across ? el.getBoundingClientRect().width : el.getBoundingClientRect().height), 0);
      const weight = sum(sizes);
      if (!px || !weight) return;
      const perPx = weight / px;
      const from = across ? event.clientX : event.clientY;
      const start = [sizes[index], sizes[index + 1]];
      const minPx = pane ? (across ? MIN_PANE_ACROSS_PX : MIN_PANE_DOWN_PX) : across ? MIN_ACROSS_PX : MIN_DOWN_PX;
      const minWeight = Math.min(minPx * perPx, (start[0] + start[1]) / 2);
      this.resizing = key;
      capture(divider, event.pointerId);
      const onMove = (e) => resizeNeighbours(sizes, index, ((across ? e.clientX : e.clientY) - from) * perPx, minWeight, start);
      const onUp = () => {
        this.resizing = "";
        window.removeEventListener("pointermove", onMove);
        window.removeEventListener("pointerup", onUp);
        window.removeEventListener("pointercancel", onUp);
      };
      window.addEventListener("pointermove", onMove);
      window.addEventListener("pointerup", onUp);
      window.addEventListener("pointercancel", onUp);
    },
    // Dragging a tile. A press on the side bar (not on a control) is pending until the pointer moves
    // DRAG_START_PX; the places to offer and the rectangles to hit-test are taken when it starts.
    pressBar(tile, event) {
      if (event.button !== 0 || this.drag || event.target.closest("button, .menu")) return;
      const bar = event.currentTarget;
      event.preventDefault();
      capture(bar, event.pointerId);
      this.dragStart = { x: event.clientX, y: event.clientY };
      this.drag = { tileId: tile.id, study: tile.study, label: this.dragLabel(tile), active: false, x: event.clientX, y: event.clientY, place: null, overlay: null };
      window.addEventListener("pointermove", this.onDragMove);
      window.addEventListener("pointerup", this.onDragUp);
      window.addEventListener("pointercancel", this.endDrag);
      window.addEventListener("keydown", this.onDragKey, true);
    },
    dragLabel(tile) {
      const study = this.studyOf(tile);
      const name = study ? `${study.name || "Untitled"} · ${study.type}` : this.tileTitle(tile);
      return tile.kind === "waveform" ? `${name} · ${tileLabel(tile)}` : name;
    },
    // The places and rectangles come from the tile's own tab only, so nothing outside it (the tab
    // strips, other tabs, other panes) is a place. The overlay is placed within the workspace.
    beginDrag() {
      const body = this.$el;
      const tree = this.layout.trees[this.drag.study];
      const tabBody = body.querySelector(`.ws-tab-body[data-tab="${CSS.escape(this.drag.study)}"]`);
      const rootEl = tabBody && tabBody.querySelector(":scope > .part");
      if (!tree || !rootEl) { this.endDrag(); return; }
      const toLocal = (r) => ({ left: r.left, top: r.top, right: r.right, bottom: r.bottom, width: r.width, height: r.height });
      const candidates = dropCandidates(tree, this.drag.tileId);
      const lookup = new Map(candidates.map((c) => [JSON.stringify(c.place), c.offer]));
      // row: the row split holding the area (its width and number of parts), for sizing the overlay.
      // The root is itself the area when the tab is not split.
      const areaEls = rootEl.matches(".area") ? [rootEl] : Array.from(rootEl.querySelectorAll(".area[data-area]"));
      const areas = areaEls.map((el) => {
        const parent = el.parentElement;
        const row = parent.matches(".split.row") ? { width: parent.getBoundingClientRect().width, parts: parent.querySelectorAll(":scope > .part").length } : null;
        return {
          id: el.dataset.area,
          rect: toLocal(el.getBoundingClientRect()),
          row,
          tiles: Array.from(el.querySelectorAll(":scope > .tile")).map((t) => toLocal(t.getBoundingClientRect())),
        };
      });
      this.geom = { body: body.getBoundingClientRect(), root: toLocal(rootEl.getBoundingClientRect()), areas, lookup, rootNode: tree };
      this.drag.active = true;
    },
    // The offered place under the pointer, or null: the tab's edge bands, then each area's
    // side bands, then the insertion point nearest the pointer inside an area. A place that is listed
    // but not offered highlights nothing. A place whose result duplicates an earlier candidate's is
    // shown where the pointer is: dropping there gives that same layout.
    placeAt(x, y) {
      const { root, areas, lookup } = this.geom;
      if (x < root.left || x > root.right || y < root.top || y > root.bottom) return null;
      const offer = (place) => { const key = JSON.stringify(place); return lookup.has(key) ? { listed: true, place: lookup.get(key) ? place : null } : { listed: false }; };
      const bands = [["left", x - root.left], ["right", root.right - x], ["top", y - root.top], ["bottom", root.bottom - y]];
      for (const [side, distance] of bands) {
        if (distance > EDGE_BAND_PX) continue;
        const found = offer({ kind: "edge", side });
        if (found.listed) return found.place;
      }
      const area = areas.find((a) => x >= a.rect.left && x <= a.rect.right && y >= a.rect.top && y <= a.rect.bottom);
      if (!area) return null;
      const band = Math.min(area.rect.width / 4, AREA_BAND_PX);
      if (x - area.rect.left <= band) return offer({ kind: "side", area: area.id, side: "left" }).place;
      if (area.rect.right - x <= band) return offer({ kind: "side", area: area.id, side: "right" }).place;
      const lines = area.tiles.length ? [area.tiles[0].top, ...area.tiles.slice(1).map((t, i) => (area.tiles[i].bottom + t.top) / 2), area.tiles[area.tiles.length - 1].bottom] : [area.rect.top];
      let index = 0;
      lines.forEach((line, i) => { if (Math.abs(line - y) < Math.abs(lines[index] - y)) index = i; });
      return offer({ kind: "insert", area: area.id, index }).place;
    },
    // Where a new area made by `place` would appear, in px within the workspace.
    overlayOf(place) {
      if (!place || place.kind === "insert") return null;
      const { body, root, areas, rootNode } = this.geom;
      let r;
      if (place.kind === "side") {
        const area = areas.find((a) => a.id === place.area);
        if (!area) return null;
        // An equal share of the row it joins, or half of the area it splits.
        const w = Math.min(area.rect.width, area.row ? area.row.width / (area.row.parts + 1) : area.rect.width / 2);
        r = { left: place.side === "left" ? area.rect.left : area.rect.right - w, top: area.rect.top, width: w, height: area.rect.height };
      } else {
        const acrossDir = place.side === "left" || place.side === "right";
        const dir = acrossDir ? "row" : "column";
        const parts = rootNode && rootNode.type === "split" && rootNode.dir === dir ? rootNode.children.length + 1 : 2;
        const span = (acrossDir ? root.width : root.height) / parts;
        r = acrossDir
          ? { left: place.side === "left" ? root.left : root.right - span, top: root.top, width: span, height: root.height }
          : { left: root.left, top: place.side === "top" ? root.top : root.bottom - span, width: root.width, height: span };
      }
      return { left: r.left - body.left, top: r.top - body.top, width: r.width, height: r.height };
    },
    onDragMove(event) {
      const drag = this.drag;
      if (!drag) return;
      drag.x = event.clientX;
      drag.y = event.clientY;
      if (!drag.active) {
        if (Math.hypot(event.clientX - this.dragStart.x, event.clientY - this.dragStart.y) < DRAG_START_PX) return;
        this.beginDrag();
        if (!this.drag) return;
      }
      const place = this.placeAt(event.clientX, event.clientY);
      if (JSON.stringify(place) !== JSON.stringify(drag.place)) {
        drag.place = place;
        drag.overlay = this.overlayOf(place);
      }
    },
    onDragUp() {
      const drag = this.drag;
      if (drag && drag.active && drag.place) {
        const root = applyDrop(this.layout.trees[drag.study], drag.tileId, drag.place);
        if (root) this.layout.trees[drag.study] = root;
      }
      this.endDrag();
    },
    onDragKey(event) {
      if (event.key !== "Escape") return;
      event.preventDefault();
      event.stopPropagation();
      this.endDrag();
    },
    endDrag() {
      window.removeEventListener("pointermove", this.onDragMove);
      window.removeEventListener("pointerup", this.onDragUp);
      window.removeEventListener("pointercancel", this.endDrag);
      window.removeEventListener("keydown", this.onDragKey, true);
      this.geom = null;
      this.drag = null;
    },
    isMoving(tile) { return Boolean(this.drag && this.drag.active && this.drag.tileId === tile.id); },
    // Dragging a trace chip copies the trace into another chart of the same study. A press on a chip
    // (not on its buttons) is pending until the pointer moves DRAG_START_PX; released before that,
    // it selects the trace. The target tiles and their rectangles are taken when the drag starts.
    pressChip(tile, index, event) {
      if (event.button !== 0 || this.drag || this.traceDrag || event.target.closest("button")) return;
      const trace = tile.traces[index];
      if (!trace) return;
      event.preventDefault();
      capture(event.currentTarget, event.pointerId);
      this.traceStart = { x: event.clientX, y: event.clientY };
      this.traceDrag = {
        tileId: tile.id, study: tile.study, probe: trace.probe, kind: trace.kind, label: traceLabel(trace), colour: index % TRACE_COLOURS,
        active: false, x: event.clientX, y: event.clientY, targets: [], over: null,
      };
      window.addEventListener("pointermove", this.onTraceMove);
      window.addEventListener("pointerup", this.onTraceUp);
      window.addEventListener("pointercancel", this.endTraceDrag);
      window.addEventListener("keydown", this.onTraceKey, true);
    },
    beginTraceDrag() {
      const drag = this.traceDrag;
      const body = this.$el;
      const targets = this.tiles.filter((t) => t.kind === "waveform" && t.id !== drag.tileId && t.study === drag.study && !tileHasTrace(t, drag.probe, drag.kind)
        && (!isAcStudy(this.studyOf(t)) || t.traces[0].kind === drag.kind));
      this.traceRects = targets.map((t) => {
        const el = body && body.querySelector(`article.tile[data-tile="${CSS.escape(t.id)}"]`);
        return { id: t.id, rect: el ? el.getBoundingClientRect() : null };
      }).filter((t) => t.rect);
      drag.targets = this.traceRects.map((t) => t.id);
      drag.active = true;
    },
    onTraceMove(event) {
      const drag = this.traceDrag;
      if (!drag) return;
      drag.x = event.clientX;
      drag.y = event.clientY;
      if (!drag.active) {
        if (Math.hypot(event.clientX - this.traceStart.x, event.clientY - this.traceStart.y) < DRAG_START_PX) return;
        this.beginTraceDrag();
      }
      const x = event.clientX;
      const y = event.clientY;
      const hit = this.traceRects.find(({ rect }) => x >= rect.left && x <= rect.right && y >= rect.top && y <= rect.bottom);
      drag.over = hit ? hit.id : null;
    },
    onTraceUp() {
      const drag = this.traceDrag;
      if (drag && drag.active && drag.over) {
        const target = this.tiles.find((t) => t.id === drag.over);
        if (target) addTrace(target, drag.probe, drag.kind);
      } else if (drag && !drag.active) {
        const tile = this.tiles.find((t) => t.id === drag.tileId);
        const index = tile ? tile.traces.findIndex((t) => sameTrace(t, drag.probe, drag.kind)) : -1;
        if (index >= 0) this.selectTrace(tile, index);
      }
      this.endTraceDrag();
    },
    onTraceKey(event) {
      if (event.key !== "Escape") return;
      event.preventDefault();
      event.stopPropagation();
      this.endTraceDrag();
    },
    endTraceDrag() {
      window.removeEventListener("pointermove", this.onTraceMove);
      window.removeEventListener("pointerup", this.onTraceUp);
      window.removeEventListener("pointercancel", this.endTraceDrag);
      window.removeEventListener("keydown", this.onTraceKey, true);
      this.traceRects = [];
      this.traceDrag = null;
    },
    // The classes a tile takes while a trace is dragged: trace-target when it accepts the trace,
    // trace-over as well when the pointer is over it.
    traceTargetClass(tile) {
      const drag = this.traceDrag;
      if (!drag || !drag.active || !drag.targets.includes(tile.id)) return null;
      return drag.over === tile.id ? ["trace-target", "trace-over"] : "trace-target";
    },
    // Dragging a tab reorders its strip or moves it to another pane (see tabDropCandidates). A press
    // on a tab is pending until the pointer moves DRAG_START_PX; released before that, it activates
    // the tab. The places to offer and the rectangles to hit-test are taken when the drag starts:
    // each strip's tabs in that strip's content coordinates (so they hold while it scrolls), each
    // pane and its body, and the workspace body (the box around every pane body).
    pressTab(id, event) {
      if (event.button !== 0 || this.drag || this.traceDrag || this.tabDrag) return;
      const el = event.currentTarget;
      event.preventDefault();
      // Focus leaves what had it, as a click would take it, so an open editor (a description being typed) commits first.
      if (document.activeElement && document.activeElement !== el && document.activeElement.blur) document.activeElement.blur();
      capture(el, event.pointerId);
      this.tabStart = { x: event.clientX, y: event.clientY };
      this.tabDrag = { id, active: false, x: event.clientX, y: event.clientY, place: null, bar: null, overlay: null };
      window.addEventListener("pointermove", this.onTabMove);
      window.addEventListener("pointerup", this.onTabUp);
      window.addEventListener("pointercancel", this.endTabDrag);
      window.addEventListener("keydown", this.onTabKey, true);
    },
    beginTabDrag() {
      const rect = (el) => { const r = el.getBoundingClientRect(); return { left: r.left, top: r.top, right: r.right, bottom: r.bottom, width: r.width, height: r.height }; };
      const panes = this.panes.map((pane) => {
        const paneEl = this.$el.querySelector(`.pane[data-pane="${CSS.escape(pane.id)}"]`);
        const strip = this.strips[pane.id];
        const bodyEl = this.paneEls[pane.id];
        if (!paneEl || !strip || !bodyEl) return null;
        const box = strip.getBoundingClientRect();
        const offset = strip.scrollLeft - box.left;
        const tabs = Array.from(strip.querySelectorAll(":scope > .ws-tab")).map((el) => {
          const r = el.getBoundingClientRect();
          return { left: r.left + offset, right: r.right + offset };
        });
        return { id: pane.id, strip, tabs, rect: rect(paneEl), body: rect(bodyEl) };
      }).filter(Boolean);
      const root = this.$el.querySelector(".ws-panes");
      if (!panes.length || !root) { this.endTabDrag(); return; }
      const bodies = panes.map((p) => p.body);
      const work = {
        left: Math.min(...bodies.map((r) => r.left)), top: Math.min(...bodies.map((r) => r.top)),
        right: Math.max(...bodies.map((r) => r.right)), bottom: Math.max(...bodies.map((r) => r.bottom)),
      };
      const candidates = tabDropCandidates(this.layout, this.tabDrag.id);
      const lookup = new Map(candidates.map((c) => [JSON.stringify(c.place), c.offer]));
      this.tabGeom = { section: this.$el.getBoundingClientRect(), root: rect(root), work, panes, lookup };
      this.tabDrag.active = true;
    },
    // Where in a strip the pointer would insert the tab: the number of tabs whose midpoint is left of
    // it, and the bar's x between those tabs (in the strip's content coordinates).
    stripPlace(p, x) {
      const cx = x - p.strip.getBoundingClientRect().left + p.strip.scrollLeft;
      const rects = p.tabs;
      let index = rects.findIndex((r) => cx < (r.left + r.right) / 2);
      if (index < 0) index = rects.length;
      const bar = !rects.length ? 0 : index === 0 ? rects[0].left : index === rects.length ? rects[index - 1].right : (rects[index - 1].right + rects[index].left) / 2;
      return { index, bar };
    },
    // The offered place under the pointer: { place, bar } or nulls. A strip (its box, or up to
    // TAB_SLACK_PX above it) gives an insertion point, offered or not. Elsewhere the hits, in order,
    // are the workspace body's edge bands, the edge band of the pane body under the pointer (a third
    // of its width or height, at most PANE_BAND_PX, the nearest edge winning) and that pane's body;
    // the first that is offered wins. A place whose result duplicates an earlier candidate's is shown
    // where the pointer is, as for tiles: dropping there gives that same arrangement.
    tabPlaceAt(x, y) {
      const { work, panes, lookup } = this.tabGeom;
      const offered = (place) => Boolean(lookup.get(JSON.stringify(place)));
      for (const p of panes) {
        const box = p.strip.getBoundingClientRect();
        if (x < box.left || x > box.right || y < Math.max(p.rect.top, box.top - TAB_SLACK_PX) || y > box.bottom) continue;
        const { index, bar } = this.stripPlace(p, x);
        const place = { kind: "strip", pane: p.id, index };
        return offered(place) ? { place, bar: { pane: p.id, x: bar } } : { place: null, bar: null };
      }
      const hits = [];
      const inside = (r) => x >= r.left && x <= r.right && y >= r.top && y <= r.bottom;
      if (inside(work)) {
        const bands = [["left", x - work.left], ["right", work.right - x], ["top", y - work.top], ["bottom", work.bottom - y]];
        for (const [side, distance] of bands.sort((a, b) => a[1] - b[1])) if (distance <= EDGE_BAND_PX) hits.push({ kind: "edge", side });
      }
      const p = panes.find((q) => inside(q.body));
      if (p) {
        const r = p.body;
        const across = Math.min(r.width / 3, PANE_BAND_PX);
        const downBand = Math.min(r.height / 3, PANE_BAND_PX);
        const near = [["left", (x - r.left) / across], ["right", (r.right - x) / across], ["top", (y - r.top) / downBand], ["bottom", (r.bottom - y) / downBand]]
          .filter(([, d]) => d <= 1).sort((a, b) => a[1] - b[1]);
        if (near.length) hits.push({ kind: "split", pane: p.id, side: near[0][0] });
        hits.push({ kind: "body", pane: p.id });
      }
      const place = hits.find(offered) || null;
      return { place, bar: null };
    },
    // Where `place` would put the tab, in px within the workspace: the whole pane body, the half of
    // the pane on the split's side, or the share of the workspace a new pane along its edge takes.
    tabOverlayOf(place) {
      if (!place || place.kind === "strip") return null;
      const { section, root, panes } = this.tabGeom;
      let r;
      if (place.kind === "edge") {
        const acrossDir = place.side === "left" || place.side === "right";
        const tree = this.layout.panes;
        const parts = tree.type === "split" && tree.dir === (acrossDir ? "row" : "column") ? tree.children.length + 1 : 2;
        const span = (acrossDir ? root.width : root.height) / parts;
        r = acrossDir
          ? { left: place.side === "left" ? root.left : root.right - span, top: root.top, width: span, height: root.height }
          : { left: root.left, top: place.side === "top" ? root.top : root.bottom - span, width: root.width, height: span };
      } else {
        const p = panes.find((q) => q.id === place.pane);
        if (!p) return null;
        if (place.kind === "body") r = p.body;
        else {
          const box = p.rect;
          const w = box.width / 2;
          const h = box.height / 2;
          r = { left: place.side === "right" ? box.right - w : box.left, top: place.side === "bottom" ? box.bottom - h : box.top,
                width: place.side === "left" || place.side === "right" ? w : box.width, height: place.side === "top" || place.side === "bottom" ? h : box.height };
        }
      }
      return { left: r.left - section.left, top: r.top - section.top, width: r.width, height: r.height };
    },
    // Follow the pointer: the place under it, its insertion bar or overlay, and, near either end of
    // the strip under it, scrolling that strip, faster closer to the end.
    tabTrack() {
      const drag = this.tabDrag;
      const { place, bar } = this.tabPlaceAt(drag.x, drag.y);
      if (JSON.stringify(place) !== JSON.stringify(drag.place)) { drag.place = place; drag.overlay = this.tabOverlayOf(place); }
      if (JSON.stringify(bar) !== JSON.stringify(drag.bar)) drag.bar = bar;
    },
    onTabMove(event) {
      const drag = this.tabDrag;
      if (!drag) return;
      drag.x = event.clientX;
      drag.y = event.clientY;
      if (!drag.active) {
        if (Math.hypot(event.clientX - this.tabStart.x, event.clientY - this.tabStart.y) < DRAG_START_PX) return;
        this.beginTabDrag();
        if (!this.tabDrag) return;
      }
      this.tabTrack();
      const p = this.tabGeom.panes.find((q) => {
        const box = q.strip.getBoundingClientRect();
        return drag.x >= box.left && drag.x <= box.right && drag.y >= box.top - TAB_SLACK_PX && drag.y <= box.bottom;
      });
      let near = 0;
      if (p) {
        const box = p.strip.getBoundingClientRect();
        near = drag.x < box.left + TAB_EDGE_PX ? -(box.left + TAB_EDGE_PX - drag.x) : drag.x > box.right - TAB_EDGE_PX ? drag.x - (box.right - TAB_EDGE_PX) : 0;
      }
      this.tabScrollStrip = p ? p.strip : null;
      this.tabSpeed = Math.round((near / TAB_EDGE_PX) * TAB_SCROLL_PX);
      if (this.tabSpeed && !this.tabFrame) this.tabFrame = requestAnimationFrame(this.tabScroll);
    },
    tabScroll() {
      const drag = this.tabDrag;
      this.tabFrame = 0;
      if (!drag || !drag.active || !this.tabSpeed || !this.tabScrollStrip) return;
      this.tabScrollStrip.scrollLeft += this.tabSpeed;
      this.tabTrack();
      this.tabFrame = requestAnimationFrame(this.tabScroll);
    },
    // A release without a drag activates the tab; on an offered place it moves the tab there (see
    // applyTabDrop and commitTabDrop); anywhere else nothing changes.
    onTabUp() {
      const drag = this.tabDrag;
      if (drag && !drag.active) this.pickTab(drag.id);
      else if (drag && drag.place) {
        const next = applyTabDrop(this.layout, drag.id, drag.place);
        if (next) this.commitTabDrop(next, drag.id);
      }
      this.endTabDrag();
    },
    onTabKey(event) {
      if (event.key !== "Escape") return;
      event.preventDefault();
      event.stopPropagation();
      this.endTabDrag();
    },
    endTabDrag() {
      window.removeEventListener("pointermove", this.onTabMove);
      window.removeEventListener("pointerup", this.onTabUp);
      window.removeEventListener("pointercancel", this.endTabDrag);
      window.removeEventListener("keydown", this.onTabKey, true);
      if (this.tabFrame) cancelAnimationFrame(this.tabFrame);
      this.tabFrame = 0;
      this.tabSpeed = 0;
      this.tabScrollStrip = null;
      this.tabGeom = null;
      this.tabDrag = null;
    },
    // Whether the drop gap shows before tile `index` of `area` (or after its last tile).
    gapAt(area, index) {
      const place = this.drag && this.drag.active ? this.drag.place : null;
      return Boolean(place && place.kind === "insert" && place.area === area.id && place.index === index);
    },
    tileLabel,
    // The rows of an op result for one kind: [[label, value], ...].
    valueRows(result, kind) {
      const byName = (result.probes && result.probes[kind]) || {};
      return Object.entries(byName).map(([name, value]) => [probeLabel(name, kind), value]);
    },
    hasValues(result) { return PROBE_KINDS.some((kind) => this.valueRows(result, kind).length); },
    siFormat,
  },
  template: `
    <section class="workspace" :class="{ dragging: (drag && drag.active) || (traceDrag && traceDrag.active) || (tabDrag && tabDrag.active) }">
      <PaneView :node="layout.panes" class="ws-panes"/>
      <template v-if="ready">
        <Teleport v-for="id in bodies" :key="id" :to="targetOf(id)" :disabled="!targetOf(id)" defer>
          <div v-show="shownTabs.has(id)" class="ws-tab-body" :data-tab="id" role="tabpanel" :aria-label="tabName(id)">
            <div v-if="!layout.trees[id]" class="tab-empty">
              <template v-if="canRun(id)">
                <p class="muted">{{ tabName(id) }} has not run yet. Running it adds its results here.</p>
                <button v-if="sweepRunning(id)" class="primary" data-action="cancel" :disabled="results[id].sweep.cancelling" @click="act('cancel', id)" :title="'Cancel ' + tabName(id)"
                        :aria-label="'Cancel ' + tabName(id)"><Icon name="stop_circle"/>Cancel</button>
                <template v-else>
                  <button v-if="canSweep(id)" class="primary" data-action="run_sweep" :disabled="running || statuses[id] === 'running'" @click="act('run_sweep', id)" :title="'Run sweep ' + tabName(id)"><Icon name="playlist_play"/>Run sweep</button>
                  <button :class="{ primary: !canSweep(id) }" data-action="run" :disabled="running || statuses[id] === 'running'" @click="act('run', id)" :title="'Run ' + tabName(id)"><Icon name="play_circle"/>Run</button>
                </template>
              </template>
              <p v-else class="muted">{{ tabName(id) }} ({{ tabType(id) }}) cannot be run from the UI.</p>
            </div>
            <SplitView v-else :node="layout.trees[id]" class="ws-root">
              <template #tile="{ tile, area, index }">
                <nav class="tile-bar" :data-tile="tile.id" :ref="(el) => observeBar(tile.id, el)" :aria-label="'Controls of ' + tileName(tile)" @pointerdown="pressBar(tile, $event)">
                  <span class="grip" role="img" :title="'Move ' + tileName(tile) + ': drag to another place'" :aria-label="'Move ' + tileName(tile)"><Icon name="drag_indicator"/></span>
                  <span class="status" :class="statusOf(tile)" :title="statusOf(tile)"><Icon v-if="STATUS_ICON[statusOf(tile)]" :name="STATUS_ICON[statusOf(tile)]"/></span>
                  <Menu v-if="shows(tile, 'group')" :text="labels[tile.group]" :items="groupChoices(tile)" :selected="tile.group" title="X-group: tiles in a group share the time axis"
                        :label="'X-group of ' + tileName(tile)" @select="regroup(tile, $event)" />
                  <button v-if="shows(tile, 'fit')" data-action="fit" @click="act('fit', tile.id)" title="Fit: show the whole run" aria-label="Fit"><Icon name="fit_screen"/></button>
                  <button v-if="shows(tile, 'x')" class="toggle" :class="{ on: xShown(tile) }" :disabled="!views[viewKey(tile)] || !views[viewKey(tile)].x" @click="toggleX(viewKey(tile), tile)"
                          :aria-pressed="xShown(tile)" title="X cursors X1 and X2, shared by the x-group" :aria-label="'X cursors of ' + tileName(tile)"><Icon name="width"/></button>
                  <button v-if="shows(tile, 'y')" class="toggle" :class="{ on: yShown(tile) }" :disabled="waveState(tile) !== 'ok'" @click="toggleY(tile)"
                          :aria-pressed="yShown(tile)" title="Y cursors Y1 and Y2 for this tile" :aria-label="'Y cursors of ' + tileName(tile)"><Icon name="height"/></button>
                  <Menu v-if="shows(tile, 'download')" icon="download" :items="sweepFiles(tile)" :disabled="!canDownload(tile)" title="Download the sweep's data files"
                        :label="'Download ' + tileName(tile)" @select="downloadSweep(tile, $event)" />
                  <Menu v-if="shows(tile, 'export')" icon="download" :items="exportChoices(tile)" :disabled="!canExport(tile)" title="Export" :label="'Export ' + tileName(tile)" @select="exportTile(tile, $event)" />
                  <TracesMenu v-if="shows(tile, 'traces')" :tile="tile" :study="studyOf(tile)" :label="tileName(tile)" :panel-open="Boolean(tile.tracesPanel)" :disabled="!studyOf(tile)"
                              @expand="openPanel(tile)" @close-panel="closePanel(tile)" />
                  <button v-if="shows(tile, 'settings')" class="settings-trigger toggle" :class="{ on: settings && settings.tileId === tile.id }" @click="openSettings(tile, $event)"
                          :aria-expanded="String(Boolean(settings && settings.tileId === tile.id))" :title="isAcTile(tile) ? 'Tile settings: units, frequency axis and grid' : 'Tile settings: grid'"
                          :aria-label="'Settings of ' + tileName(tile)"><Icon name="tune"/></button>
                  <button v-if="shows(tile, 'up')" :disabled="index === 0" @click="move(area, index, -1)" title="Move up" aria-label="Move tile up"><Icon name="arrow_upward"/></button>
                  <button v-if="shows(tile, 'down')" :disabled="index === area.tiles.length - 1" @click="move(area, index, 1)" title="Move down" aria-label="Move tile down"><Icon name="arrow_downward"/></button>
                  <button v-if="shows(tile, 'close')" data-action="close_tile" @click="act('close_tile', tile.id)" title="Close" :aria-label="'Close tile ' + tileTitle(tile)"><Icon name="close"/></button>
                  <Menu v-if="folded(tile)" icon="more_horiz" data-action="fit close_tile" :items="overflowItems(tile, area, index)" title="More controls" :label="'More controls of ' + tileName(tile)"
                        @select="$event === 'fit' ? act('fit', tile.id) : $event === 'close' ? act('close_tile', tile.id) : overflowPick(tile, area, index, $event)" />
                </nav>
                <div v-if="tile.kind === 'values'" class="tile-body">
                  <div class="tile-title">{{ tileTitle(tile) }}<small>{{ studyOf(tile) && studyOf(tile).type }}</small></div>
                  <template v-if="sweepOf(tile.study)">
                    <div v-if="notices[tile.id]" class="notice errtext">{{ notices[tile.id] }}<button @click="dismiss(tile)" title="Dismiss" aria-label="Dismiss"><Icon name="close"/></button></div>
                    <div v-if="sweepRunning(tile.study)" class="sweep-progress" role="status">
                      <span>{{ sweepOf(tile.study).cancelling ? 'Cancelling after point ' + sweepOf(tile.study).done + ' of ' + sweepOf(tile.study).total : 'Point ' + sweepOf(tile.study).done + ' of ' + sweepOf(tile.study).total }}</span>
                      <progress :max="sweepOf(tile.study).total" :value="sweepOf(tile.study).done"></progress>
                      <button data-action="cancel" :disabled="sweepOf(tile.study).cancelling" @click="act('cancel', tile.study)" :aria-label="'Cancel ' + tileTitle(tile)">Cancel</button>
                    </div>
                    <div v-else-if="sweepOf(tile.study).state === 'cancelled'" class="run-notice muted" role="note">Cancelled after {{ sweepOf(tile.study).done }} of {{ sweepOf(tile.study).total }} points</div>
                    <div v-if="sweepStale(tile.study)" class="run-notice muted" role="note">These results are from an earlier version of this study.</div>
                    <div v-if="resultOf(tile).status === 'error' && !sweepOf(tile.study).results.length" class="errtext">{{ resultOf(tile).error }}</div>
                    <template v-else>
                      <div v-if="resultOf(tile).status === 'error'" class="errtext">{{ resultOf(tile).error }}</div>
                      <table class="results sweep-points" :aria-label="'Points of ' + tileTitle(tile)">
                        <thead><tr><th class="num">point</th><th v-for="c in sweepColumns(tile.study)" :key="c" :title="sweepColumnName(tile.study, c) !== c ? c : null">{{ sweepColumnName(tile.study, c) }}</th><th>status</th>
                          <th v-for="[kind, name, label] in sweepProbes(tile.study)" :key="kind + name" class="num">{{ label }}</th></tr></thead>
                        <tbody>
                          <tr v-for="p in sweepOf(tile.study).results" :key="p.point" :class="{ failed: p.status !== 'ok' }">
                            <td class="num">{{ p.point }}</td><td v-for="c in sweepColumns(tile.study)" :key="c">{{ p.values[c] }}</td>
                            <td :title="p.error || ''">{{ p.status === 'ok' ? 'ok' : p.error }}</td>
                            <td v-for="[kind, name] in sweepProbes(tile.study)" :key="kind + name" class="num">{{ p.status === 'ok' ? probeValue(p, kind, name) : '' }}</td>
                          </tr>
                        </tbody>
                      </table>
                    </template>
                  </template>
                  <div v-else-if="statusOf(tile) === 'running'" class="muted">Running&hellip;</div>
                  <table v-else-if="resultOf(tile) && resultOf(tile).status === 'ok' && !resultOf(tile).run_id" class="results">
                    <tbody v-for="kind in PROBE_KINDS" :key="kind" v-show="valueRows(resultOf(tile), kind).length">
                      <tr class="subhead"><th>{{ kind === 'voltage' ? 'Voltage' : 'Current' }}</th><th class="num">{{ UNIT[kind] }}</th></tr>
                      <tr v-for="[name, value] in valueRows(resultOf(tile), kind)" :key="name"><td>{{ name }}</td><td class="num">{{ typeof value === 'number' ? siFormat(value, UNIT[kind], 6) : value }}</td></tr>
                    </tbody>
                    <tbody v-if="!hasValues(resultOf(tile))"><tr><td colspan="2" class="muted">No probes.</td></tr></tbody>
                  </table>
                  <div v-else-if="resultOf(tile) && resultOf(tile).status !== 'ok'" class="errtext">{{ resultOf(tile).error }}</div>
                  <div v-else-if="resultOf(tile)" class="muted">This study's results are waveforms; add a waveform tile for one of its probes.</div>
                  <div v-else class="muted">Not run yet.</div>
                </div>
                <div v-else class="tile-body wave">
                  <SweepRoleBar v-if="sweepTile(tile) || opTile(tile)" :axes="familyAxesOf(tile)" :roles="rolesOf(tile)" :family="familyOf(tile)" :subset="tile.sweep && tile.sweep.subset"
                                :x-axes="opTile(tile) ? sweepAxesOf(tile.study) : null" :scale="opTile(tile) ? xScaleOf(tile) : ''" :scales="opTile(tile) ? opView(tile).scales : []"
                                @x="chooseX(tile, $event)" @scale="chooseScale(tile, $event)"
                                :label="tileName(tile)" :traces="roleTraces(tile)" :is-ac="isAcStudy(studyOf(tile))" @family="chooseFamily(tile, $event)" @slice-axis="(key, to) => chooseSliceAxis(tile, key, to)"
                                @step="(key, delta) => stepSlice(tile, key, delta)" @subset="setSubset(tile, $event)"
                                @select-trace="selectTrace(tile, $event)" @toggle-part="(i, part) => togglePart(tile, i, part)" />
                  <div class="wave-row">
                  <aside v-if="tile.tracesPanel" class="traces-panel" :aria-label="'Traces panel of ' + tileName(tile)">
                    <div class="tp-head"><span>Traces</span>
                      <button type="button" class="tl-icon" @click="closePanel(tile)" title="Close the traces panel" :aria-label="'Close traces panel of ' + tileName(tile)"><Icon name="close"/></button>
                    </div>
                    <TraceList :tile="tile" :study="studyOf(tile)" :label="tileName(tile)" mode="panel" :autofocus="focusPanel === tile.id" />
                  </aside>
                  <div class="wave-inner">
                  <WaveformPlot v-if="views[viewKey(tile)]" :key="viewKey(tile)" :ref="(el) => setPlot(tile.id, el)" :shown="shownTabs.has(id)" :xy="opView(tile)"
                                :tile="tile" :study="studyOf(tile)" :result="resultOf(tile)" :point="pointLabel(tile)"
                                :family="familyOf(tile)" :point-title="pointLabel(tile, true)" @pick-curve="pickCurve(tile, $event)" :view="views[viewKey(tile)]" :fit-signal="fits[tile.id] || 0" :ycursor="ycursors[tile.id]" :axis-width="axisWidthOf(area)" @axis-width="axisNeeds[tile.id] = $event"
                                @select-trace="selectTrace(tile, $event)" @chip-down="(i, e) => pressChip(tile, i, e)"
                                @x-range="setX(viewKey(tile), $event)" @fit="fitGroup(viewKey(tile))" @hover="setHover(viewKey(tile), $event)" @hot="setHot(viewKey(tile), $event)"
                                @x-cursor="moveX(viewKey(tile), $event)" @x-release="releaseX(viewKey(tile))" @y-cursor="moveY(tile, $event)">
                    <template #notice><div v-if="notices[tile.id] && waveState(tile) === 'ok'" class="notice errtext">{{ notices[tile.id] }}<button @click="dismiss(tile)" title="Dismiss" aria-label="Dismiss"><Icon name="close"/></button></div></template>
                  </WaveformPlot>
                  <div v-if="waveState(tile) === 'running' && isOpTile(tile) && sweepOf(tile.study)" class="state muted">Running&hellip; point {{ sweepOf(tile.study).done || 0 }} of {{ sweepOf(tile.study).total }}</div>
                  <div v-else-if="waveState(tile) === 'running'" class="state muted">Running&hellip;</div>
                  <div v-else-if="waveState(tile) === 'single'" class="state muted">Sweep plots need a sweep run: enable a sweep axis of {{ tileTitle(tile) }} and run it.</div>
                  <div v-else-if="waveState(tile) === 'nothing'" class="state muted">No point at these slice values has finished ok.</div>
                  <div v-else-if="waveState(tile) === 'idle'" class="state muted">Not run yet.</div>
                  <div v-else-if="waveState(tile) === 'error'" class="state errtext">{{ resultOf(tile).error }}</div>
                  <div v-else-if="waveState(tile) === 'absent'" class="state muted">{{ tileLabel(tile) }} {{ tile.traces.length > 1 ? 'are' : 'is' }} not in the latest run of {{ tileTitle(tile) }}.</div>
                  </div>
                  </div>
                </div>
              </template>
            </SplitView>
          </div>
        </Teleport>
      </template>
      <div v-if="drag && drag.overlay" class="drop-overlay" :style="{ left: drag.overlay.left + 'px', top: drag.overlay.top + 'px', width: drag.overlay.width + 'px', height: drag.overlay.height + 'px' }"></div>
      <div v-if="tabDrag && tabDrag.overlay" class="drop-overlay" :style="{ left: tabDrag.overlay.left + 'px', top: tabDrag.overlay.top + 'px', width: tabDrag.overlay.width + 'px', height: tabDrag.overlay.height + 'px' }"></div>
      <div v-if="settings && settingsTile()" class="tile-settings" role="dialog" :aria-label="'Settings of ' + tileName(settingsTile())"
           :style="{ left: settings.left + 'px', top: settings.top + 'px' }">
        <template v-if="isAcTile(settingsTile())">
          <label>Magnitude
            <select :value="acOf(settingsTile()).mag" data-action="set_ac_units" @change="act('set_ac_units', settingsTile().id, { magnitude: $event.target.value })" aria-label="Magnitude unit">
              <option value="abs">|A| ({{ settingsTile().traces[0].kind === 'current' ? 'A' : 'V' }})</option>
              <option value="db">dB ({{ settingsTile().traces[0].kind === 'current' ? 'dBA' : 'dBV' }})</option>
              <option value="dbm">dBm</option>
            </select></label>
          <label v-if="acOf(settingsTile()).mag === 'dbm'" :class="{ warn: settings.bad }" :title="settings.bad ? 'Enter a positive number of ohms, e.g. 50, 600 or 1k.' : 'Reference impedance for dBm'">Impedance
            <span class="ohms"><input :value="settings.ohms" data-action="set_ac_units" @input="act('set_ac_units', settingsTile().id, ohmsArgs($event.target.value))" aria-label="Reference impedance in ohms">Ω</span></label>
          <label>Phase
            <select :value="acOf(settingsTile()).phase" data-action="set_ac_units" @change="act('set_ac_units', settingsTile().id, { phase: $event.target.value })" aria-label="Phase unit">
              <option value="deg">degrees</option><option value="rad">radians</option>
            </select></label>
          <label>Frequency axis
            <select :value="acOf(settingsTile()).xscale" data-action="set_x_scale" @change="act('set_x_scale', settingsTile().id, { scale: $event.target.value })" aria-label="Frequency axis">
              <option value="log" :disabled="logUnavailable(settingsTile())">logarithmic</option><option value="lin">linear</option>
            </select></label>
        </template>
        <label v-if="familyOf(settingsTile())">Curve colours
          <select :value="familyOf(settingsTile()).scheme" @change="setScheme(settingsTile(), $event.target.value)" aria-label="Curve colours">
            <option value="gradient">gradient</option><option value="categorical">categorical</option>
          </select></label>
        <label class="check"><input type="checkbox" :checked="tileGrid(settingsTile())" @change="setGrid(settingsTile(), $event.target.checked)"> Grid</label>
      </div>
      <div v-if="drag && drag.active" class="drag-ghost" :style="{ left: drag.x + 12 + 'px', top: drag.y + 12 + 'px' }">{{ drag.label }}</div>
      <div v-if="traceDrag && traceDrag.active" class="drag-ghost trace-ghost" :class="'tc' + traceDrag.colour" :style="{ left: traceDrag.x + 12 + 'px', top: traceDrag.y + 12 + 'px' }">{{ traceDrag.label }}</div>
    </section>`,
  setup() { return { STATUS_ICON, PROBE_KINDS, UNIT, tileGrid }; },
};
