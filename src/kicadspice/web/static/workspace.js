// The results workspace: a layout model of tiles (plain functions, no DOM) and the components
// that render it. Each study has a tab of its own holding its tiles in a split tree of areas.
//
// layout = { version: 3, panes, trees }
// panes  = { type: "pane", id, tabs: [studyId, ...], active: studyId | null }
//          the tab strip: its order and its active tab (one pane for now; panes side by side will
//          make this a split tree whose leaves are panes, so the trees are kept apart from it)
// trees  = { [studyId]: node | null }                   each tab's split tree (null: an empty tab)
// node   = { type: "split", dir: "row" | "column", children: [node, ...], sizes: [weight, ...] }
//        | { type: "area", id, tiles: [tile, ...], sizes: [weight, ...] }
// tile   = { id, kind: "values", study }
//        | { id, kind: "waveform", study, group, traces: [trace, ...], selected }
//          group: x-group id; tiles in one group share time. selected: the selected trace's key.
// trace  = { probe, kind: "voltage" | "current", hidden }      key: "<kind>:<probe>"
//
// Layouts saved before charts held several traces have one probe per waveform tile ({ probe,
// probeKind }); they load as one-trace tiles. Those saved before current probes have no probeKind
// and read as voltage.
//
// A "row" split puts its children side by side, a "column" split stacks them; an area stacks its
// tiles. `sizes` are flex weights, so parts keep their proportions when the window is resized.
// Every edit ends with normalise(), so the tree has no empty areas, no split with one child, and
// alternates direction from level to level. The tree functions below take one tab's tree root.
// Every tile is in its own study's tree, tile ids are unique across the layout, and an x-group's
// tiles all belong to one study.
//
// Version 2 (one tree for every study's tiles) loads as one tab per study, each keeping its tiles'
// arrangement; version 1 (a single column of tiles) loads as one area of version 2.
import { nextTick } from "./vendor/vue.esm-browser.prod.js";
import { Icon } from "./icons.js";
import { TRACE_COLOURS, createWaveformPlot, fitRange, interpolate, siFormat } from "./plot.js";
import { PROBE_KINDS, UNIT, probeItems, probeLabel } from "./probes.js";

export const LAYOUT_VERSION = 3;
export const STATUS_ICON = { idle: null, running: "progress_activity", ok: "check_circle", error: "error" };
// Study types the UI can run.
export const RUNNABLE_TYPES = ["op", "tran"];
// The most areas a straight line across a tab may cross, across and down.
export const CAP = 3;
// The smallest a part may be resized to: across (width) and down (height), in CSS px.
const MIN_ACROSS_PX = 120;
const MIN_DOWN_PX = 80;
// Side bar geometry, in CSS px (keep in step with .tile-bar in app.css): its vertical padding, the
// grip and the status slots (each with its gap) and each control (with its gap).
const BAR_PAD = 6;
const BAR_GRIP = 20;
const BAR_STATUS = 20;
const BAR_CONTROL = 24;
// Each tile kind's side bar controls, top to bottom.
const BAR = { waveform: ["group", "fit", "x", "y", "export", "add", "up", "down", "close"], values: ["up", "down", "close"] };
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

const newId = () => (window.crypto && crypto.randomUUID ? crypto.randomUUID() : `t${Date.now()}${Math.random().toString(16).slice(2)}`);
const isText = (v) => typeof v === "string";
const sameName = (a, b) => a.toLowerCase() === b.toLowerCase();
const sum = (values) => values.reduce((a, b) => a + b, 0);
const mean = (values) => (values.length ? sum(values) / values.length : 1);
const goodWeight = (w) => typeof w === "number" && Number.isFinite(w) && w > 0;

export function emptyLayout() {
  return { version: LAYOUT_VERSION, panes: { type: "pane", id: newId(), tabs: [], active: null }, trees: {} };
}

// Reconcile the tabs with the config's studies (in place; returns the layout): a study with no tab
// gets an empty one at the end of the strip, a tab whose study is gone is dropped with its tree,
// and an active tab that is gone falls back to the tab at the same place, else the last.
export function syncTabs(layout, studies) {
  const ids = studies.map((s) => s.id);
  const known = new Set(ids);
  const pane = layout.panes;
  const before = pane.tabs;
  const tabs = before.filter((id, i) => known.has(id) && before.indexOf(id) === i);
  for (const id of ids) if (!tabs.includes(id)) tabs.push(id);
  for (const id of Object.keys(layout.trees)) if (!known.has(id)) delete layout.trees[id];
  for (const id of tabs) if (!(id in layout.trees)) layout.trees[id] = null;
  if (!tabs.includes(pane.active)) {
    const at = Math.max(0, before.indexOf(pane.active));
    pane.active = tabs.length ? tabs[Math.min(at, tabs.length - 1)] : null;
  }
  if (tabs.join("\u0000") !== before.join("\u0000")) pane.tabs = tabs;
  return layout;
}

export const newArea = (tiles = [], sizes = tiles.map(() => 1)) => ({ type: "area", id: newId(), tiles, sizes });

// Tidy a tree in place and return its new root (null when no tile is left): empty areas are removed,
// a split with one child is replaced by that child, and a split inside a split of the same direction
// is merged into it, its weights scaled to fill the slot it had.
export function normalise(node) {
  if (!node) return null;
  if (node.type === "area") return node.tiles.length ? node : null;
  const children = [];
  const sizes = [];
  node.children.forEach((child, i) => {
    const kept = normalise(child);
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
export function allAreas(root) {
  if (!root) return [];
  return root.type === "area" ? [root] : root.children.flatMap(allAreas);
}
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

// How many areas a line across (left to right) or down (top to bottom) the node crosses at most.
export function across(node) {
  if (node.type === "area") return 1;
  const counts = node.children.map(across);
  return node.dir === "row" ? sum(counts) : Math.max(...counts);
}
export function down(node) {
  if (node.type === "area") return 1;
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

export const traceKey = (trace) => `${trace.kind}:${trace.probe}`;
const sameTrace = (trace, probe, kind) => trace.kind === kind && sameName(trace.probe, probe);
// Whether a waveform tile shows probe `probe` of kind `kind` as a trace.
export const tileHasTrace = (tile, probe, kind) => tile.kind === "waveform" && tile.traces.some((t) => sameTrace(t, probe, kind));
export const newTrace = (probe, kind) => ({ probe, kind, hidden: false });
// The selected trace of a waveform tile (its first when the stored key matches none).
export const selectedTrace = (tile) => tile.traces.find((t) => traceKey(t) === tile.selected) || tile.traces[0];

// A stored trace, or null when it cannot be read.
function readTrace(trace) {
  if (!trace || !isText(trace.probe)) return null;
  return { probe: trace.probe, kind: trace.kind === "current" ? "current" : "voltage", hidden: trace.hidden === true };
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
  return { id: tile.id, kind: "waveform", study: tile.study, group: tile.group, traces, selected };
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

// A stored version 3 layout's pane and trees. A tree that exceeds the cap becomes an empty tab, and
// tiles kept under another study's tree are dropped.
function readTabs(value) {
  const pane = value.panes;
  if (!pane || pane.type !== "pane" || !Array.isArray(pane.tabs) || !value.trees || typeof value.trees !== "object") throw new Malformed();
  const ids = new Set();
  const trees = {};
  for (const [study, node] of Object.entries(value.trees)) {
    if (node === null) { trees[study] = null; continue; }
    const tree = readNode(node, ids);
    keepTiles(tree, (tile) => tile.study === study);
    const root = normalise(tree);
    trees[study] = withinCap(root) ? root : null;
  }
  const tabs = pane.tabs.filter(isText);
  splitGroups(trees, [...tabs, ...Object.keys(trees).filter((id) => !tabs.includes(id))]);
  return { panes: { type: "pane", id: isText(pane.id) ? pane.id : newId(), tabs, active: isText(pane.active) ? pane.active : null }, trees };
}

// A stored layout, reconciled with the config's studies (see syncTabs); empty tabs when it is
// missing, from an unknown version, or malformed. Versions 1 and 2 become one tab per study in
// config order (see splitShared). An active tab whose study is not in the config is replaced by
// the first tab.
export function parseLayout(value, studies = []) {
  const layout = emptyLayout();
  if (value && typeof value === "object") {
    try {
      if (value.version === 1 || value.version === 2) layout.trees = splitShared(readShared(value), studies);
      else if (value.version === LAYOUT_VERSION) Object.assign(layout, readTabs(value));
    } catch (error) {
      if (!(error instanceof Malformed)) throw error;
    }
  }
  if (!studies.some((s) => s.id === layout.panes.active)) layout.panes.active = null;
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

// A probe name made safe for a file name, as the CLI does for its CSV files.
export const sanitizeName = (name) => String(name).replace(/[^A-Za-z0-9._-]/g, "_");
// Lower-case name with each run of other characters as one "-", trimmed; the id if nothing is left.
// Keep in step with kebab_name in src/kicadspice/cli.py.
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

// X cursors start at one third and two thirds of the visible range.
export const thirds = ([min, max]) => [min + (max - min) / 3, min + (2 * (max - min)) / 3];

// The summary entry for a probe of a kind in a tran run result (probe names are case-insensitive).
const runProbe = (result, probe, kind) => {
  const byName = result && result.status === "ok" && result.probes ? result.probes[kind] : null;
  if (!byName) return null;
  const key = Object.keys(byName).find((name) => sameName(name, probe));
  return key === undefined ? null : key;
};
const traceLabel = (trace) => probeLabel(trace.probe, trace.kind);
// A waveform tile's name in labels: its traces' probes, in order.
const tileLabel = (tile) => tile.traces.map(traceLabel).join(", ");

// A button that opens a list of choices beside it. items: [[value, label, opts?], ...]; `selected`,
// when given, marks the current value. opts: { checked (a check box item when given), disabled,
// sep (a divider above the item) }. The list is fixed-positioned (tiles clip their overflow), opens
// to the right of the button and flips upward where it would pass the bottom of the workspace.
// Arrow keys move, Home and End jump, Escape or a click outside closes.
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
      const trigger = this.$refs.trigger.getBoundingClientRect();
      const list = this.$refs.list;
      if (!list) return;
      const room = this.$el.closest(".workspace");
      const bottom = Math.min(room ? room.getBoundingClientRect().bottom : window.innerHeight, window.innerHeight);
      const height = list.offsetHeight;
      const top = trigger.top + height > bottom ? Math.max(0, trigger.bottom - height) : trigger.top;
      this.pos = { left: trigger.right + 2, top };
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

// The most traces one /waveforms request may ask for (keep in step with the server).
const MAX_FETCH_TRACES = 16;
const GATE_STATS = [["min", "min"], ["max", "max"], ["pp", "p-p"], ["mean", "mean"], ["rms", "rms"]];

// The plot of one waveform tile. It owns the uPlot instance, its value-axis state and data
// fetching; the time range belongs to the x-group (`view.x`) and changes go through `x-range`.
// The tile's traces, their hidden flags and its selection belong to the tile; chip actions are
// emitted (select-trace, toggle-trace, remove-trace with the trace's index, and chip-down with the
// index and the pointer event, for dragging a trace). While its tab is hidden (`shown` false) it
// does not fetch: what it would have fetched is marked pending and fetched once it is shown.
const WaveformPlot = {
  components: { Icon },
  // axisWidth: { left, right }, the value-axis widths shared by the aligned tiles; the plot reports
  // its own needs through axis-width.
  props: { tile: Object, study: Object, result: Object, view: Object, fitSignal: Number, ycursor: Object, axisWidth: Object, shown: { type: Boolean, default: true } },
  emits: ["x-range", "fit", "hover", "hot", "x-cursor", "x-release", "y-cursor", "axis-width", "select-trace", "toggle-trace", "remove-trace", "chip-down"],
  // dataVersion counts setData calls so readout values interpolated from the plotted data recompute.
  data() { return { failure: "", dataVersion: 0, exact: null, measureError: "", labelLeft: 0, labelRight: 0, labelTop: 0 }; },
  computed: {
    // The latest run, when it succeeded (whether or not it recorded the tile's probes).
    runDone() { return Boolean(this.result && this.result.status === "ok" && this.result.run_id); },
    // Each trace with what the plot and the chips need. colour: its palette index.
    traceInfo() {
      const selected = selectedTrace(this.tile);
      return this.tile.traces.map((trace, i) => ({
        i, key: traceKey(trace), probe: trace.probe, kind: trace.kind, label: traceLabel(trace), unit: UNIT[trace.kind] || "V",
        colour: i % TRACE_COLOURS, hidden: Boolean(trace.hidden), selected: trace === selected,
        present: this.runDone && runProbe(this.result, trace.probe, trace.kind) !== null,
      }));
    },
    runId() { return this.traceInfo.some((t) => t.present) ? this.result.run_id : null; },
    // The traces drawn, measured and exported: shown and in the latest run.
    visible() { return this.traceInfo.filter((t) => t.present && !t.hidden); },
    // The trace the readout measures: the selected one, while it is drawn.
    measured() { const s = this.selected; return s && s.present && !s.hidden ? [s] : []; },
    selected() { return this.traceInfo.find((t) => t.selected) || this.traceInfo[0]; },
    selectedUnit() { return this.selected ? this.selected.unit : "V"; },
    // What the plot needs to lay out its series and axes; a trace not in the run is drawn as hidden.
    plotTraces() { return this.traceInfo.map((t) => ({ unit: t.unit, hidden: t.hidden || !t.present })); },
    plotKey() { return JSON.stringify(this.plotTraces); },
    // The traces fetched: every one in the run (hidden ones too, so showing one needs no fetch).
    fetchList() { return this.traceInfo.filter((t) => t.present).slice(0, MAX_FETCH_TRACES).map(({ probe, kind, key }) => ({ probe, kind, key })); },
    fetchKey() { return this.runId ? JSON.stringify([this.runId, this.fetchList.map((t) => t.key)]) : null; },
    xCursors() { const c = this.view.cursors; return c && c.shown ? c : null; },
    yCursors() { const c = this.ycursor; return c && c.shown && c.y1 !== null ? c : null; },
    yUnit() { return this.yCursors ? this.yCursors.unit || "V" : this.selectedUnit; },
    // Y cursors that are shown but not yet placed on the selected trace's axis.
    yToPlace() { const c = this.ycursor; return Boolean(c && c.shown && (c.y1 === null || (c.unit || "V") !== this.selectedUnit)); },
    // Identifies the cursor times and traces a measurement belongs to; null while a cursor is dragged.
    cursorKey() { return this.runId && this.xCursors ? JSON.stringify([this.runId, this.xCursors.x1, this.xCursors.x2, this.measured.map((t) => t.key)]) : null; },
    measureKey() { return this.view.dragging ? null : this.cursorKey; },
    hovering() { const t = this.view.hover; return Boolean(this.runId) && t !== null && t !== undefined; },
    overlay() {
      const s = this.selected;
      const line = this.hovering && s && s.present && !s.hidden ? this.plotted(s.i, this.view.hover) : null;
      return {
        hover: this.runId ? this.view.hover : null,
        hoverValue: line,
        hoverUnit: this.selectedUnit,
        x: this.xCursors ? { x1: this.xCursors.x1, x2: this.xCursors.x2 } : null,
        y: this.yCursors ? { y1: this.yCursors.y1, y2: this.yCursors.y2, unit: this.yUnit } : null,
        hot: this.view.hot,
      };
    },
    // The study's name and type: the start of the plot label, before the chips.
    plotId() { return this.study ? [this.study.name || "Untitled", this.study.type].join(" · ") : ""; },
    // The pointer's position: the hover time and the selected trace's value there (where the
    // crosshair lines cross), dashes while the pointer is not over the group.
    position() {
      if (!this.hovering) return { x: "—", y: "—" };
      const v = this.overlay.hoverValue;
      return { x: siFormat(this.view.hover, "s"), y: v === null || v === undefined ? "—" : siFormat(v, this.selectedUnit) };
    },
    // The readout, for the selected trace: { head, row, columns, error }. head holds the cursor
    // times, ΔX and 1/ΔX (while the X cursors are shown) and the Y cursors; row, while the X cursors
    // are shown and the selected trace is drawn, holds its values at X1 and X2 and its gate
    // statistics. Each item is { label, text, w, cls }; `w` picks a fixed width (t: time, v: value;
    // see .readout .f in app.css). The two lines form one grid, so labels and values line up.
    readout() {
      const fmt = (v, unit) => (v === null || v === undefined ? "—" : siFormat(v, unit));
      const c = this.xCursors && this.runId ? this.xCursors : null;
      const trace = this.measured[0] || null;
      const exact = c && this.exact && this.exact.key === this.cursorKey ? this.exact : null;
      const m = exact && trace ? exact.byKey[trace.key] : null;
      // The trace's value at cursor i (time t): exact once measured, interpolated from the plot while not.
      const valueAt = (i, t) => {
        if (exact) return fmt(m ? m.values[i] : null, trace.unit);
        const v = this.plotted(trace.i, t);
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
  },
  watch: {
    runId() { this.failure = ""; this.adoptRun(); },
    fetchKey(key) { if (key) this.schedule(); },
    plotKey() {
      if (!this.plot) return;
      this.plot.setTraces(this.plotTraces);
      this.applyData();
      this.fitAxes();
    },
    "view.x"(range) { if (range) { this.x = range; this.plot.setX(...range); this.schedule(); } },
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
    this.y = { V: false, A: false }; // value axes the user has zoomed or panned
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
        if (name[0] === "x") this.$emit("x-cursor", { name, value });
        else this.$emit("y-cursor", { [name]: value });
      },
      onCursorRelease: (name) => { if (name[0] === "x") this.$emit("x-release"); },
      onAxisWidth: (needs) => this.$emit("axis-width", needs),
      // The labels follow the plotting area's edges; a narrower plotting area needs fewer samples.
      onLayout: (left, width, top) => {
        this.labelLeft = left;
        this.labelTop = top;
        this.labelRight = Math.max(0, this.$refs.plot.clientWidth - left - width);
        if (width > 0 && width !== this.lastWidth) { this.lastWidth = width; if (this.plot) this.schedule(); }
      },
    }, this.plotTraces);
    if (this.axisWidth) this.plot.setAxisMin(this.axisWidth);
    this.plot.setOverlay(this.overlay);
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
      if (this.runId && !this.view.x) this.$emit("x-range", [this.result.t0, this.result.t1]);
    },
    fit() { this.y.V = false; this.y.A = false; this.$emit("fit"); this.fitAxes(); this.schedule(); },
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
    applyData() {
      if (!this.plot) return;
      const fetched = this.fetched || { time: [], byKey: {} };
      this.plot.setData(fetched.time, this.traceInfo.map((t) => (t.present ? fetched.byKey[t.key] || null : null)));
      this.dataVersion += 1;
    },
    // Fit each value axis the user has not zoomed to its visible traces over the visible time range.
    fitAxes() {
      const fetched = this.fetched;
      const range = this.view.x;
      if (!fetched || !this.plot) return;
      for (const unit of ["V", "A"]) {
        if (this.y[unit]) continue;
        const traces = this.visible.filter((t) => t.unit === unit && fetched.byKey[t.key]);
        if (!traces.length) continue;
        const all = [];
        const inside = [];
        for (const t of traces) {
          fetched.byKey[t.key].forEach((v, i) => {
            all.push(v);
            if (range && fetched.time[i] >= range[0] && fetched.time[i] <= range[1]) inside.push(v);
          });
        }
        this.plot.setY(unit, ...fitRange(inside.length ? inside : all));
      }
    },
    async load() {
      if (!this.shown) { this.pending.fetch = true; return; }
      const runId = this.runId;
      const range = this.view.x;
      const width = this.plot.plotWidth;
      const traces = this.fetchList;
      if (!runId || !range || !(width > 0) || !traces.length) return;
      if (this.controller) this.controller.abort();
      const controller = new AbortController();
      this.controller = controller;
      const body = { traces: traces.map(({ probe, kind }) => ({ probe, kind })), t0: range[0], t1: range[1], width };
      try {
        const response = await fetch(`/api/runs/${runId}/waveforms`, {
          method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), signal: controller.signal,
        });
        const data = await response.json().catch(() => ({}));
        if (!response.ok) { this.failure = response.status === 404 ? "gone" : (data.error || response.statusText); return; }
        this.failure = "";
        const byKey = {};
        traces.forEach((t, i) => { byKey[t.key] = data.traces[i].values; });
        this.fetched = { time: data.time, byKey };
        this.applyData();
        this.fitAxes();
      } catch (error) {
        if (error.name !== "AbortError") this.failure = error.message;
      } finally {
        if (this.controller === controller) this.controller = null;
      }
    },
    // Trace i's value at t on the plotted data (approximate where the data is decimated).
    plotted(i, t) {
      void this.dataVersion;
      const data = this.plot ? this.plot.data : [[]];
      const values = data[i + 1];
      return values ? interpolate(data[0], values, t) : null;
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
        const body = { probe: trace.probe, kind: trace.kind, times: [c.x1, c.x2], gate: lo < hi ? { t0: lo, t1: hi } : null, options: {} };
        const response = await fetch(`/api/runs/${this.runId}/measure`, {
          method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), signal: controller.signal,
        });
        const data = await response.json().catch(() => ({}));
        if (!response.ok) throw new Error(data.error || response.statusText);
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
    png(title) { return this.plot.toPng({ title, labels: this.traceInfo.map((t) => t.label) }); },
    chipTitle(t) { return `${t.label}: click to select, drag onto another chart of this study to copy it there`; },
  },
  template: `
    <div class="plot" ref="plot"></div>
    <div class="plot-label head" :style="{ left: labelLeft + 'px', maxWidth: 'calc(100% - ' + (labelLeft + 8) + 'px)' }">
      <span class="id">{{ plotId }}</span>
      <span v-if="selected" class="pos" :class="['tc' + selected.colour, { blank: !hovering }]" :title="'Pointer position on ' + selected.label">
        <Icon name="trip_origin" class="ring"/><span class="f t">{{ position.x }}</span>,<span class="f v">{{ position.y }}</span>
      </span>
    </div>
    <div class="plot-label chips" :style="{ right: labelRight + 'px', top: labelTop + 'px' }">
      <span v-for="t in traceInfo" :key="t.key" class="trace-chip" :class="['tc' + t.colour, { selected: t.selected, hidden: t.hidden, absent: runDone && !t.present }]"
            role="button" tabindex="0" :aria-pressed="String(t.selected)" :aria-label="'Select trace ' + t.label" :title="chipTitle(t)"
            :data-trace="t.key" @pointerdown="$emit('chip-down', t.i, $event)" @keydown.enter.self.prevent="$emit('select-trace', t.i)" @keydown.space.self.prevent="$emit('select-trace', t.i)">
        <span class="name">{{ t.label }}</span>
        <span v-if="runDone && !t.present" class="note">not in the latest run</span>
        <button type="button" class="chip-btn" @click="$emit('toggle-trace', t.i)" :title="(t.hidden ? 'Show ' : 'Hide ') + t.label" :aria-label="(t.hidden ? 'Show trace ' : 'Hide trace ') + t.label"
                :aria-pressed="String(!t.hidden)"><Icon :name="t.hidden ? 'visibility_off' : 'visibility'"/></button>
        <button type="button" class="chip-btn" @click="$emit('remove-trace', t.i)" :title="'Remove ' + t.label" :aria-label="'Remove trace ' + t.label"><Icon name="close"/></button>
      </span>
    </div>
    <slot name="notice"></slot>
    <div v-if="readout" class="readout" :style="{ gridTemplateColumns: 'max-content repeat(' + readout.columns + ', max-content max-content)' }">
      <span class="tname"></span>
      <template v-for="(item, i) in readout.head" :key="'h' + i"><b :class="item.cls">{{ item.label }}</b><span class="f" :class="item.w">{{ item.text }}</span></template>
      <template v-for="k in readout.columns - readout.head.length" :key="'hp' + k"><span></span><span></span></template>
      <template v-if="readout.row">
        <span class="tname" :class="'tc' + readout.row.trace.colour">{{ readout.row.trace.label }}</span>
        <template v-for="(item, i) in readout.row.items" :key="'r' + i"><b :class="item.cls">{{ item.label }}</b><span class="f" :class="item.w">{{ item.text }}</span></template>
        <template v-for="k in readout.columns - readout.row.items.length" :key="'rp' + k"><span></span><span></span></template>
      </template>
      <span v-if="readout.error" class="errtext full">{{ readout.error }}</span>
    </div>
    <div v-if="failure === 'gone'" class="state muted">The run is no longer on the server; run the study again.</div>
    <div v-else-if="failure" class="state errtext">{{ failure }}</div>`,
};

// Route a pointer's events to `el` while it is pressed (a pointer that is no longer down cannot be captured).
function capture(el, pointerId) {
  try { el.setPointerCapture(pointerId); } catch { /* moves still reach the window while the pointer is over the page */ }
}

// A stable Vue key for a node: an area's id, or for a split the id of its first area.
const nodeKey = (node) => (node.type === "area" ? node.id : `split:${allAreas(node)[0].id}`);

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

export const Workspace = {
  components: { WaveformPlot, Icon, Menu, SplitView },
  props: {
    layout: { type: Object, required: true },
    studies: { type: Array, required: true },
    statuses: { type: Object, required: true },
    results: { type: Object, required: true },
    // The study selected in the app's list: its tab is the active one (see follow).
    selected: { type: String, default: null },
    running: { type: Boolean, default: false },
  },
  // activate: a tab was pressed (the app selects its study); run: an empty tab's Run button.
  emits: ["activate", "run"],
  provide() { return { ws: this }; },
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
  // tabDrag: the tab being dragged, or null: { id, active (moved far enough), x, y (pointer), index
  //       (where it would be inserted among the tabs, or null off the strip), bar (the insertion bar's
  //       x within the strip's content, or null) }.
  // Views and Y cursors of every tab are kept here, and every tab's tiles stay mounted (hidden
  // tabs with v-show), so a tab shows its zoom, cursors and plots as it was left.
  data() { return { resizing: "", views: {}, ycursors: {}, fits: {}, notices: {}, axisNeeds: {}, barHeights: {}, drag: null, traceDrag: null, tabDrag: null }; },
  computed: {
    pane() { return this.layout.panes; },
    activeTab() { return this.pane.tabs.includes(this.pane.active) ? this.pane.active : null; },
    // The tab bodies, in a fixed order, so reordering tabs does not move their tiles in the DOM.
    bodies() { return Object.keys(this.layout.trees); },
    tiles() { return Object.values(this.layout.trees).flatMap(allTiles); },
    // Each tab's group labels, numbered within the tab, and all of them by group id (group ids are unique).
    tabLabels() { return Object.fromEntries(Object.entries(this.layout.trees).map(([id, root]) => [id, groupLabels(root)])); },
    labels() { return Object.assign({}, ...Object.values(this.tabLabels)); },
    // The active tab's tiles that are not shown: its values tile for an op study, for a tran study
    // each probe that no waveform tile in the tab shows as a trace.
    addable() {
      const study = this.studyById(this.activeTab);
      if (!study) return [];
      const root = this.layout.trees[study.id];
      if (study.type === "op") return findTile(root, study.id) ? [] : [{ key: "values", study: study.id, label: "Values" }];
      if (study.type !== "tran") return [];
      return probeItems(study).filter(({ probe, kind }) => !findWaveformTile(root, study.id, probe, kind))
        .map(({ probe, kind }) => ({ key: `${kind}:${probe}`, study: study.id, probe, kind, label: probeLabel(probe, kind) }));
    },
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
    // The active tab follows the selected study, also once a new study's tab exists.
    selected: { immediate: true, handler() { this.follow(); } },
    layout() { this.follow(); },
    "pane.tabs"() { this.follow(); },
    activeTab(id) { if (id) nextTick(() => this.revealTab(id)); },
  },
  created() {
    this.plots = {};
    this.bars = {};
    this.tabRects = [];
    this.tabSpeed = 0;
    this.tabFrame = 0;
    this.barObserver = new ResizeObserver((entries) => {
      // A bar in a hidden tab measures 0: it keeps the height it had when last shown.
      for (const entry of entries) if (entry.target.clientHeight > 0) this.barHeights[entry.target.dataset.tile] = entry.target.clientHeight;
    });
  },
  // The active tab stays in view when the strip is resized.
  mounted() {
    this.stripObserver = new ResizeObserver(() => { if (this.activeTab && !this.tabDrag) this.revealTab(this.activeTab); });
    this.stripObserver.observe(this.$refs.strip);
  },
  beforeUnmount() { this.barObserver.disconnect(); this.stripObserver.disconnect(); this.endDrag(); this.endTraceDrag(); this.endTabDrag(); },
  methods: {
    studyById(id) { return this.studies.find((s) => s.id === id); },
    studyOf(tile) { return this.studyById(tile.study); },
    follow() {
      const id = this.selected;
      if (id && id !== this.pane.active && this.pane.tabs.includes(id)) this.pane.active = id;
    },
    activate(id) { this.$emit("activate", id); },
    tabEl(id) { return this.$refs.strip ? this.$refs.strip.querySelector(`.ws-tab[data-tab="${CSS.escape(id)}"]`) : null; },
    revealTab(id) { const el = this.tabEl(id); if (el) el.scrollIntoView({ inline: "nearest", block: "nearest" }); },
    tabName(id) { const study = this.studyById(id); return study ? study.name || "Untitled" : ""; },
    tabType(id) { const study = this.studyById(id); return study ? study.type : ""; },
    tabStatus(id) { return this.statuses[id] || "idle"; },
    canRun(id) { const study = this.studyById(id); return Boolean(study && RUNNABLE_TYPES.includes(study.type)); },
    tileTitle(tile) { const study = this.studyOf(tile); return study ? study.name || "Untitled" : "a removed study"; },
    // The tile's name in control labels: the probe for a waveform tile, the study's name for a values tile.
    tileName(tile) { return tile.kind === "waveform" ? tileLabel(tile) : this.tileTitle(tile); },
    statusOf(tile) { return this.statuses[tile.study] || "idle"; },
    resultOf(tile) { return this.results[tile.study]; },
    move(area, index, delta) { moveTile(area, index, delta); },
    close(tile, area, index) { this.layout.trees[tile.study] = closeTile(this.layout.trees[tile.study], area, index); },
    add(event) {
      const entry = this.addable.find((a) => a.key === event.target.value);
      event.target.value = "";
      if (!entry) return;
      const root = this.layout.trees[entry.study];
      if (entry.probe === undefined) { if (!findTile(root, entry.study)) addTile(this.layout, entry.study); }
      else if (!findWaveformTile(root, entry.study, entry.probe, entry.kind)) addWaveformTiles(this.layout, entry.study, [{ probe: entry.probe, kind: entry.kind }]);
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
    toggleTrace(tile, index) { const trace = tile.traces[index]; if (trace) trace.hidden = !trace.hidden; },
    removeTraceAt(tile, area, areaIndex, index) { if (!removeTrace(tile, index)) this.close(tile, area, areaIndex); },
    // The study's probes the tile does not show yet, as menu items: [["<kind>:<probe>", label], ...].
    addChoices(tile) {
      const study = this.studyOf(tile);
      return study ? missingTraces(tile, probeItems(study)).map(({ probe, kind }) => [`${kind}:${probe}`, probeLabel(probe, kind)]) : [];
    },
    addTraceTo(tile, value) {
      const [kind, probe] = String(value).split(/:(.*)/s);
      if (probe !== undefined && probe !== "") addTrace(tile, probe, kind === "current" ? "current" : "voltage");
    },
    setX(group, range) { if (this.views[group]) this.views[group].x = range; },
    pressFit(tile) { this.fits[tile.id] = (this.fits[tile.id] || 0) + 1; },
    // Fit: the union of the time ranges of the runs the group's tiles plot.
    fitGroup(group) {
      let min = Infinity;
      let max = -Infinity;
      for (const tile of this.tiles) {
        const result = tile.kind === "waveform" && tile.group === group ? this.resultOf(tile) : null;
        if (result && result.status === "ok" && result.t1 > result.t0) { min = Math.min(min, result.t0); max = Math.max(max, result.t1); }
      }
      if (max > min) this.setX(group, [min, max]);
    },
    dismiss(tile) { delete this.notices[tile.id]; },
    setHover(group, t) { if (this.views[group]) this.views[group].hover = t; },
    setHot(group, name) { if (this.views[group]) this.views[group].hot = name; },
    xShown(tile) { const c = this.views[tile.group] && this.views[tile.group].cursors; return Boolean(c && c.shown); },
    yShown(tile) { const c = this.ycursors[tile.id]; return Boolean(c && c.shown); },
    // Show or hide a group's X cursors; the first time, place them at thirds of the visible range.
    toggleX(group) {
      const view = this.views[group];
      if (!view) return;
      if (view.cursors) view.cursors.shown = !view.cursors.shown;
      else if (view.x) { const [x1, x2] = thirds(view.x); view.cursors = { shown: true, x1, x2 }; }
    },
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
      const choices = [["png", "PNG"], ["csv-visible", "CSV (visible range)"], ["csv-run", "CSV (whole run)"]];
      if (this.xShown(tile)) choices.push(["csv-gate", "CSV (X1–X2)"]);
      return choices;
    },
    // The traces an export holds: shown, and recorded by the latest run.
    exportTraces(tile) {
      const result = this.resultOf(tile);
      return tile.traces.filter((t) => !t.hidden && runProbe(result, t.probe, t.kind) !== null);
    },
    async exportTile(tile, kind) {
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
        const view = this.views[tile.group];
        let range = null;
        if (kind === "csv-visible") range = view.x;
        if (kind === "csv-gate") { const { x1, x2 } = view.cursors; range = [Math.min(x1, x2), Math.max(x1, x2)]; }
        if (range) { params.set("t0", String(range[0])); params.set("t1", String(range[1])); }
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
    barOf(tile) { return BAR[tile.kind] || BAR.values; },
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
      const view = this.views[tile.group];
      const ok = tile.kind === "waveform" && this.waveState(tile) === "ok";
      const build = {
        group: () => this.groupChoices(tile).map(([group, label], j) => [`group:${group}`, group === "new" ? "New X-group" : `X-group ${label}`, { checked: group === tile.group, sep: j === 0 }]),
        fit: () => [["fit", "Fit", { sep: true }]],
        x: () => [["x", "X cursors", { checked: this.xShown(tile), disabled: !view || !view.x }]],
        y: () => [["y", "Y cursors", { checked: this.yShown(tile), disabled: !ok }]],
        export: () => this.exportChoices(tile).map(([kind, label], j) => [`export:${kind}`, `Export ${label}`, { disabled: !this.canExport(tile), sep: j === 0 }]),
        add: () => {
          const choices = this.addChoices(tile);
          if (!choices.length) return [["add:", "Add trace", { disabled: true, sep: true }]];
          return choices.map(([value, label], j) => [`add:${value}`, `Add ${label}`, { sep: j === 0 }]);
        },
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
      else if (action === "x") this.toggleX(tile.group);
      else if (action === "y") this.toggleY(tile);
      else if (action === "export") this.exportTile(tile, arg);
      else if (action === "add") this.addTraceTo(tile, arg);
      else if (action === "up") this.move(area, i, -1);
      else if (action === "down") this.move(area, i, 1);
      else if (action === "close") this.close(tile, area, i);
    },
    regroup(tile, value) {
      setTileGroup(tile, value === "new" ? null : value);
    },
    waveState(tile) {
      const status = this.statusOf(tile);
      const result = this.resultOf(tile);
      if (status === "running") return "running";
      if (!result) return "idle";
      if (result.status !== "ok") return "error";
      return tile.traces.some((t) => runProbe(result, t.probe, t.kind) !== null) ? "ok" : "absent";
    },
    canExport(tile) { return this.waveState(tile) === "ok" && this.exportTraces(tile).length > 0; },
    // Drag the divider after part `index` of a weights array (a split's children or an area's
    // tiles): pixels convert to weight using the parts' current sizes along `dir`.
    startResize(sizes, index, event, dir, key) {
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
      const minWeight = Math.min((across ? MIN_ACROSS_PX : MIN_DOWN_PX) * perPx, (start[0] + start[1]) / 2);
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
    // strip, other tabs) is a place.
    beginDrag() {
      const body = this.$refs.body;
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
    // Where a new area made by `place` would appear, in px within the workspace body.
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
      const body = this.$refs.body;
      const targets = this.tiles.filter((t) => t.kind === "waveform" && t.id !== drag.tileId && t.study === drag.study && !tileHasTrace(t, drag.probe, drag.kind));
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
    // Dragging a tab along the strip reorders the tabs. A press on a tab is pending until the pointer
    // moves DRAG_START_PX; released before that, it activates the tab. The tabs' positions are taken
    // when the drag starts, in the strip's content coordinates, so they hold while the strip scrolls.
    pressTab(id, event) {
      if (event.button !== 0 || this.drag || this.traceDrag || this.tabDrag) return;
      const el = event.currentTarget;
      event.preventDefault();
      // Focus leaves what had it, as a click would take it, so an open editor (a description being typed) commits first.
      if (document.activeElement && document.activeElement !== el && document.activeElement.blur) document.activeElement.blur();
      capture(el, event.pointerId);
      this.tabStart = { x: event.clientX, y: event.clientY };
      this.tabDrag = { id, active: false, x: event.clientX, y: event.clientY, index: null, bar: null };
      window.addEventListener("pointermove", this.onTabMove);
      window.addEventListener("pointerup", this.onTabUp);
      window.addEventListener("pointercancel", this.endTabDrag);
      window.addEventListener("keydown", this.onTabKey, true);
    },
    beginTabDrag() {
      const strip = this.$refs.strip;
      const box = strip.getBoundingClientRect();
      const offset = strip.scrollLeft - box.left;
      this.tabRects = Array.from(strip.querySelectorAll(":scope > .ws-tab")).map((el) => {
        const r = el.getBoundingClientRect();
        return { left: r.left + offset, right: r.right + offset };
      });
      this.tabDrag.active = true;
    },
    // Where the pointer would insert the tab: the number of tabs whose midpoint is left of it, and
    // the bar's x between those tabs; nulls while the pointer is off the strip.
    tabPlace(x, y) {
      const strip = this.$refs.strip;
      const rects = this.tabRects;
      const box = strip.getBoundingClientRect();
      if (!rects.length || x < box.left || x > box.right || y < box.top - TAB_SLACK_PX || y > box.bottom + TAB_SLACK_PX) return { index: null, bar: null };
      const cx = x - box.left + strip.scrollLeft;
      let index = rects.findIndex((r) => cx < (r.left + r.right) / 2);
      if (index < 0) index = rects.length;
      const bar = index === 0 ? rects[0].left : index === rects.length ? rects[index - 1].right : (rects[index - 1].right + rects[index].left) / 2;
      return { index, bar };
    },
    onTabMove(event) {
      const drag = this.tabDrag;
      if (!drag) return;
      drag.x = event.clientX;
      drag.y = event.clientY;
      if (!drag.active) {
        if (Math.hypot(event.clientX - this.tabStart.x, event.clientY - this.tabStart.y) < DRAG_START_PX) return;
        this.beginTabDrag();
      }
      Object.assign(drag, this.tabPlace(drag.x, drag.y));
      // Near either end of the strip it scrolls, faster closer to the end.
      const box = this.$refs.strip.getBoundingClientRect();
      const near = drag.index === null ? 0 : drag.x < box.left + TAB_EDGE_PX ? -(box.left + TAB_EDGE_PX - drag.x) : drag.x > box.right - TAB_EDGE_PX ? drag.x - (box.right - TAB_EDGE_PX) : 0;
      this.tabSpeed = Math.round((near / TAB_EDGE_PX) * TAB_SCROLL_PX);
      if (this.tabSpeed && !this.tabFrame) this.tabFrame = requestAnimationFrame(this.tabScroll);
    },
    tabScroll() {
      const drag = this.tabDrag;
      this.tabFrame = 0;
      if (!drag || !drag.active || !this.tabSpeed) return;
      this.$refs.strip.scrollLeft += this.tabSpeed;
      Object.assign(drag, this.tabPlace(drag.x, drag.y));
      this.tabFrame = requestAnimationFrame(this.tabScroll);
    },
    onTabUp() {
      const drag = this.tabDrag;
      if (drag && !drag.active) this.activate(drag.id);
      else if (drag && drag.index !== null) {
        const tabs = [...this.pane.tabs];
        const from = tabs.indexOf(drag.id);
        if (from >= 0) {
          tabs.splice(from, 1);
          tabs.splice(drag.index > from ? drag.index - 1 : drag.index, 0, drag.id);
          if (tabs.join("\u0000") !== this.pane.tabs.join("\u0000")) this.pane.tabs = tabs;
        }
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
      this.tabRects = [];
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
      <div class="ws-strip">
        <div class="ws-tabs" ref="strip" role="tablist" aria-label="Study tabs">
          <button v-for="id in pane.tabs" :key="id" type="button" role="tab" class="ws-tab" :data-tab="id"
                  :class="{ active: id === activeTab, moving: tabDrag && tabDrag.active && tabDrag.id === id }" :aria-selected="String(id === activeTab)"
                  :title="tabName(id) + ' · ' + tabType(id) + ': drag to reorder'" @pointerdown="pressTab(id, $event)" @keydown.enter.prevent="activate(id)" @keydown.space.prevent="activate(id)">
            <span v-if="STATUS_ICON[tabStatus(id)]" class="status" :class="tabStatus(id)" :title="tabStatus(id)"><Icon :name="STATUS_ICON[tabStatus(id)]"/></span>
            <span class="label">{{ tabName(id) }}<span class="type"> · {{ tabType(id) }}</span></span>
          </button>
          <div v-if="tabDrag && tabDrag.active && tabDrag.bar !== null" class="tab-insert" :style="{ left: tabDrag.bar + 'px' }"></div>
        </div>
        <select v-if="activeTab" :value="''" :disabled="!addable.length" @change="add($event)" :aria-label="'Add tile to ' + tabName(activeTab)"
                :title="addable.length ? 'Add a tile of ' + tabName(activeTab) : 'Every tile of ' + tabName(activeTab) + ' is shown'">
          <option value="" disabled selected>+ Add tile&hellip;</option>
          <option v-for="a in addable" :key="a.key" :value="a.key">{{ a.label }}</option>
        </select>
      </div>
      <div class="ws-body" ref="body">
        <div v-if="!pane.tabs.length" class="empty ws-empty">Add a study to show its results here.</div>
        <div v-for="id in bodies" :key="id" v-show="id === activeTab" class="ws-tab-body" :data-tab="id" role="tabpanel" :aria-label="tabName(id)">
          <div v-if="!layout.trees[id]" class="tab-empty">
            <template v-if="canRun(id)">
              <p class="muted">{{ tabName(id) }} has not run yet. Running it adds its results here.</p>
              <button class="primary" :disabled="running" @click="$emit('run', id)" :title="'Run ' + tabName(id)"><Icon name="play_circle"/>Run</button>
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
                <button v-if="shows(tile, 'fit')" @click="pressFit(tile)" title="Fit: show the whole run" aria-label="Fit"><Icon name="fit_screen"/></button>
                <button v-if="shows(tile, 'x')" class="toggle" :class="{ on: xShown(tile) }" :disabled="!views[tile.group] || !views[tile.group].x" @click="toggleX(tile.group)"
                        :aria-pressed="xShown(tile)" title="X cursors X1 and X2, shared by the x-group" :aria-label="'X cursors of ' + tileName(tile)"><Icon name="width"/></button>
                <button v-if="shows(tile, 'y')" class="toggle" :class="{ on: yShown(tile) }" :disabled="waveState(tile) !== 'ok'" @click="toggleY(tile)"
                        :aria-pressed="yShown(tile)" title="Y cursors Y1 and Y2 for this tile" :aria-label="'Y cursors of ' + tileName(tile)"><Icon name="height"/></button>
                <Menu v-if="shows(tile, 'export')" icon="download" :items="exportChoices(tile)" :disabled="!canExport(tile)" title="Export" :label="'Export ' + tileName(tile)" @select="exportTile(tile, $event)" />
                <Menu v-if="shows(tile, 'add')" icon="vital_signs" :items="addChoices(tile)" :disabled="!addChoices(tile).length" title="Add trace: another probe of this study"
                      :label="'Add trace to ' + tileName(tile)" @select="addTraceTo(tile, $event)" />
                <button v-if="shows(tile, 'up')" :disabled="index === 0" @click="move(area, index, -1)" title="Move up" aria-label="Move tile up"><Icon name="arrow_upward"/></button>
                <button v-if="shows(tile, 'down')" :disabled="index === area.tiles.length - 1" @click="move(area, index, 1)" title="Move down" aria-label="Move tile down"><Icon name="arrow_downward"/></button>
                <button v-if="shows(tile, 'close')" @click="close(tile, area, index)" title="Close" :aria-label="'Close tile ' + tileTitle(tile)"><Icon name="close"/></button>
                <Menu v-if="folded(tile)" icon="more_horiz" :items="overflowItems(tile, area, index)" title="More controls" :label="'More controls of ' + tileName(tile)" @select="overflowPick(tile, area, index, $event)" />
              </nav>
              <div v-if="tile.kind === 'values'" class="tile-body">
                <div class="tile-title">{{ tileTitle(tile) }}<small>{{ studyOf(tile) && studyOf(tile).type }}</small></div>
                <div v-if="statusOf(tile) === 'running'" class="muted">Running&hellip;</div>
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
                <WaveformPlot v-if="views[tile.group]" :ref="(el) => setPlot(tile.id, el)" :shown="id === activeTab"
                              :tile="tile" :study="studyOf(tile)" :result="resultOf(tile)" :view="views[tile.group]" :fit-signal="fits[tile.id] || 0" :ycursor="ycursors[tile.id]" :axis-width="axisWidthOf(area)" @axis-width="axisNeeds[tile.id] = $event"
                              @select-trace="selectTrace(tile, $event)" @toggle-trace="toggleTrace(tile, $event)" @remove-trace="removeTraceAt(tile, area, index, $event)" @chip-down="(i, e) => pressChip(tile, i, e)"
                              @x-range="setX(tile.group, $event)" @fit="fitGroup(tile.group)" @hover="setHover(tile.group, $event)" @hot="setHot(tile.group, $event)"
                              @x-cursor="moveX(tile.group, $event)" @x-release="releaseX(tile.group)" @y-cursor="moveY(tile, $event)">
                  <template #notice><div v-if="notices[tile.id] && waveState(tile) === 'ok'" class="notice errtext">{{ notices[tile.id] }}<button @click="dismiss(tile)" title="Dismiss" aria-label="Dismiss"><Icon name="close"/></button></div></template>
                </WaveformPlot>
                <div v-if="waveState(tile) === 'running'" class="state muted">Running&hellip;</div>
                <div v-else-if="waveState(tile) === 'idle'" class="state muted">Not run yet.</div>
                <div v-else-if="waveState(tile) === 'error'" class="state errtext">{{ resultOf(tile).error }}</div>
                <div v-else-if="waveState(tile) === 'absent'" class="state muted">{{ tileLabel(tile) }} {{ tile.traces.length > 1 ? 'are' : 'is' }} not in the latest run of {{ tileTitle(tile) }}.</div>
              </div>
            </template>
          </SplitView>
        </div>
        <div v-if="drag && drag.overlay" class="drop-overlay" :style="{ left: drag.overlay.left + 'px', top: drag.overlay.top + 'px', width: drag.overlay.width + 'px', height: drag.overlay.height + 'px' }"></div>
      </div>
      <div v-if="drag && drag.active" class="drag-ghost" :style="{ left: drag.x + 12 + 'px', top: drag.y + 12 + 'px' }">{{ drag.label }}</div>
      <div v-if="traceDrag && traceDrag.active" class="drag-ghost trace-ghost" :class="'tc' + traceDrag.colour" :style="{ left: traceDrag.x + 12 + 'px', top: traceDrag.y + 12 + 'px' }">{{ traceDrag.label }}</div>
    </section>`,
  setup() { return { STATUS_ICON, PROBE_KINDS, UNIT }; },
};
