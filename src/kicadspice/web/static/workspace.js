// The results workspace: a layout model of tiles (plain functions, no DOM) and the components
// that render it. A tile refers to a study by id, so it is independent of the selection.
//
// layout = { version: 2, root: node | null }            (null: an empty workspace)
// node   = { type: "split", dir: "row" | "column", children: [node, ...], sizes: [weight, ...] }
//        | { type: "area", id, tiles: [tile, ...], sizes: [weight, ...] }
// tile   = { id, kind: "values", study }
//        | { id, kind: "waveform", study, probe, probeKind, group }   (group: x-group id; tiles in one group share time)
//          probeKind is "voltage" or "current"; layouts saved before current probes have none and read as voltage.
//
// A "row" split puts its children side by side, a "column" split stacks them; an area stacks its
// tiles. `sizes` are flex weights, so parts keep their proportions when the window is resized.
// Every edit ends with normalise(), so the tree has no empty areas, no split with one child, and
// alternates direction from level to level. Version 1 (a single column of tiles) loads as one area.
import { nextTick } from "./vendor/vue.esm-browser.prod.js";
import { Icon } from "./icons.js";
import { createWaveformPlot, fitRange, interpolate, siFormat } from "./plot.js";
import { PROBE_KINDS, UNIT, probeLabel } from "./probes.js";

export const LAYOUT_VERSION = 2;
export const STATUS_ICON = { idle: null, running: "progress_activity", ok: "check_circle", error: "error" };
// The most areas a straight line across the workspace may cross, across and down.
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
const BAR = { waveform: ["group", "fit", "x", "y", "export", "up", "down", "close"], values: ["up", "down", "close"] };
const FETCH_DEBOUNCE_MS = 60;
// Dragging a tile: how far the pointer moves before a press becomes a drag, the width of the
// workspace's edge bands, and the widest an area's side band may be (a quarter of its width otherwise).
const DRAG_START_PX = 4;
const EDGE_BAND_PX = 24;
const AREA_BAND_PX = 80;

const newId = () => (window.crypto && crypto.randomUUID ? crypto.randomUUID() : `t${Date.now()}${Math.random().toString(16).slice(2)}`);
const isText = (v) => typeof v === "string";
const sameName = (a, b) => a.toLowerCase() === b.toLowerCase();
const sum = (values) => values.reduce((a, b) => a + b, 0);
const mean = (values) => (values.length ? sum(values) / values.length : 1);
const goodWeight = (w) => typeof w === "number" && Number.isFinite(w) && w > 0;

export function emptyLayout() {
  return { version: LAYOUT_VERSION, root: null };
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

// A tile in its stored form, or null when it cannot be read.
function readTile(tile) {
  if (!tile || !isText(tile.id) || !isText(tile.study)) return null;
  if (tile.kind === "values") return { id: tile.id, kind: "values", study: tile.study };
  if (tile.kind === "waveform" && isText(tile.probe) && isText(tile.group)) {
    const probeKind = tile.probeKind === "current" ? "current" : "voltage";
    return { id: tile.id, kind: "waveform", study: tile.study, probe: tile.probe, probeKind, group: tile.group };
  }
  return null;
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

// A stored layout, or an empty one when it is missing, from an unknown version, or malformed.
// Version 1 (one column of tiles) becomes a single area holding its tiles in order, with their heights.
export function parseLayout(value) {
  const layout = emptyLayout();
  if (!value || typeof value !== "object") return layout;
  if (value.version === 1) {
    const root = value.root;
    if (!root || root.type !== "column" || !Array.isArray(root.children)) return layout;
    const { tiles, sizes } = readTiles(root.children, root.sizes);
    layout.root = normalise(newArea(tiles, sizes));
    return layout;
  }
  if (value.version !== LAYOUT_VERSION || value.root === null) return layout;
  try {
    const root = normalise(readNode(value.root, new Set()));
    if (withinCap(root)) layout.root = root;
  } catch (error) {
    if (!(error instanceof Malformed)) throw error;
  }
  return layout;
}

// The values tile for a study (op results).
export const findTile = (layout, study) => allTiles(layout.root).find((tile) => tile.kind === "values" && tile.study === study);
export const hasWaveformTiles = (layout, study) => allTiles(layout.root).some((tile) => tile.kind === "waveform" && tile.study === study);
export const findWaveformTile = (layout, study, probe, probeKind = "voltage") => allTiles(layout.root).find(
  (tile) => tile.kind === "waveform" && tile.study === study && tile.probeKind === probeKind && sameName(tile.probe, probe));

// Append a tile at the end of the bottom-right area, with an average share of its height; on an
// empty workspace the tile starts a single area.
export function addTile(layout, study, kind = "values", fields = {}) {
  if (!layout.root) layout.root = newArea();
  const area = bottomRight(layout.root);
  const tile = { id: newId(), kind, study, ...fields };
  area.sizes.push(mean(area.sizes));
  area.tiles.push(tile);
  return tile;
}

// One waveform tile per probe ({ probe, kind }), in order, all in one new x-group.
export function addWaveformTiles(layout, study, items) {
  const group = newId();
  return items.map(({ probe, kind }) => addTile(layout, study, "waveform", { probe, probeKind: kind, group }));
}

// Move a tile into x-group `group`, or into a new group of its own when `group` is null.
export function setTileGroup(tile, group) { tile.group = group || newId(); }

// "X1", "X2", ... numbered by where each group first appears, area by area.
export function groupLabels(layout) {
  const labels = {};
  for (const tile of allTiles(layout.root)) {
    if (tile.kind === "waveform" && !(tile.group in labels)) labels[tile.group] = `X${Object.keys(labels).length + 1}`;
  }
  return labels;
}

// Remove the tile at `index` of `area`; an area left empty is removed with it.
export function closeTile(layout, area, index) {
  area.tiles.splice(index, 1);
  area.sizes.splice(index, 1);
  layout.root = normalise(layout.root);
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
//   { kind: "edge", side }            a new area along the workspace's "left", "right", "top" or "bottom" edge.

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

const cloneTree = (root) => JSON.parse(JSON.stringify(root));

// Every place a drag of tile `tileId` lists, in order: insertion points, the sides of each area,
// then the workspace's edges (its top and bottom only while the root is a row). Each candidate is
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
// <kebab-name>_<type>_<probe>.<ext>, the CLI's CSV name without its clash suffix.
export const exportName = (study, probe, ext) => `${kebabName(study.name || "", study.id)}_${study.type}_${sanitizeName(probe)}.${ext}`;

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
const tileLabel = (tile) => probeLabel(tile.probe, tile.probeKind);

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

// The plot of one waveform tile. It owns the uPlot instance, its voltage-axis state and data
// fetching; the time range belongs to the x-group (`view.x`) and changes go through `x-range`.
const WaveformPlot = {
  // axisWidth: the value-axis width shared by the aligned tiles; the plot reports its own need through axis-width.
  props: { tile: Object, study: Object, result: Object, view: Object, fitSignal: Number, ycursor: Object, axisWidth: Number },
  emits: ["x-range", "fit", "hover", "hot", "x-cursor", "x-release", "y-cursor", "axis-width"],
  // dataVersion counts setData calls so readout values interpolated from the plotted data recompute.
  data() { return { failure: "", dataVersion: 0, exact: null, measureError: "", labelLeft: 0 }; },
  computed: {
    runId() { return runProbe(this.result, this.tile.probe, this.tile.probeKind) !== null ? this.result.run_id : null; },
    unit() { return UNIT[this.tile.probeKind] || "V"; },
    xCursors() { const c = this.view.cursors; return c && c.shown ? c : null; },
    yCursors() { const c = this.ycursor; return c && c.shown && c.y1 !== null ? c : null; },
    // Identifies the cursor times a measurement belongs to; null while a cursor is dragged.
    cursorKey() { return this.runId && this.xCursors ? JSON.stringify([this.runId, this.xCursors.x1, this.xCursors.x2]) : null; },
    measureKey() { return this.view.dragging ? null : this.cursorKey; },
    overlay() {
      return {
        hover: this.runId ? this.view.hover : null,
        hoverValue: this.runId && this.view.hover !== null && this.view.hover !== undefined ? this.plotted(this.view.hover) : null,
        x: this.xCursors ? { x1: this.xCursors.x1, x2: this.xCursors.x2 } : null,
        y: this.yCursors ? { y1: this.yCursors.y1, y2: this.yCursors.y2 } : null,
        hot: this.view.hot,
      };
    },
    // The study's name and type, then the probe: the start of the plot label.
    plotId() {
      const parts = this.study ? [this.study.name || "Untitled", this.study.type] : [];
      return [...parts, tileLabel(this.tile)].join(" · ");
    },
    hoverText() {
      const t = this.view.hover;
      if (!this.runId || t === null || t === undefined) return "";
      const value = this.plotted(t);
      return `${siFormat(t, "s")}, ${value === null ? "—" : siFormat(value, this.unit)}`;
    },
    // The readout strip: X cursors with values and gate statistics, then Y cursors. Each item has one
    // or more fields; `w` picks a fixed width (t: time, v: value; see .readout .f in app.css) so the
    // line does not shift as values change.
    readout() {
      const items = [];
      const unit = this.unit;
      const volts = (v) => (v === null || v === undefined ? "—" : siFormat(v, unit));
      const time = (t) => ({ text: siFormat(t, "s"), w: "t" });
      const val = (text) => ({ text, w: "v" });
      const c = this.xCursors;
      if (c && this.runId) {
        const dx = c.x2 - c.x1;
        const exact = this.exact && this.exact.key === this.cursorKey ? this.exact : null;
        const value = (i, t) => {
          if (exact) return volts(exact.values[i]);
          const v = this.plotted(t);
          return v === null ? "—" : `≈${siFormat(v, unit)}`;
        };
        items.push({ label: "X1", fields: [time(c.x1), val(value(0, c.x1))], cls: "xc" });
        items.push({ label: "X2", fields: [time(c.x2), val(value(1, c.x2))], cls: "xc" });
        items.push({ label: "ΔX", fields: [time(dx)] });
        items.push({ label: "1/ΔX", fields: [{ text: dx === 0 ? "—" : siFormat(1 / dx, "Hz"), w: "t" }] });
        const gate = exact ? exact.gate : null;
        const stat = (key) => (exact ? volts(gate ? gate[key] : null) : "…");
        for (const [key, label] of [["min", "min"], ["max", "max"], ["pp", "p-p"], ["mean", "mean"], ["rms", "rms"]]) {
          items.push({ label, fields: [val(stat(key))], cls: "gate" });
        }
        if (this.measureError) items.push({ label: "", fields: [{ text: this.measureError, w: "" }], cls: "errtext" });
      }
      const y = this.yCursors;
      if (y) {
        items.push({ label: "Y1", fields: [val(volts(y.y1))], cls: "yc" });
        items.push({ label: "Y2", fields: [val(volts(y.y2))], cls: "yc" });
        items.push({ label: "ΔY", fields: [val(volts(y.y2 - y.y1))] });
      }
      return items;
    },
  },
  watch: {
    runId() { this.failure = ""; this.adoptRun(); this.schedule(); },
    "view.x"(range) { if (range) { this.x = range; this.plot.setX(...range); this.schedule(); } },
    // Moved into a new group: it keeps showing the range it had.
    view(next) { if (!next.x) { if (this.x) this.$emit("x-range", this.x); else this.adoptRun(); } },
    fitSignal() { this.fit(); },
    overlay: { deep: true, handler(next) { if (this.plot) this.plot.setOverlay(next); } },
    measureKey(key) { if (key) this.measure(); },
    axisWidth(px) { if (this.plot) this.plot.setAxisMin(px || 0); },
    // First shown: Y1 and Y2 start at one third and two thirds of the visible voltage range.
    ycursor: {
      deep: true,
      handler(c) { if (c && c.shown && c.y1 === null && this.plot) { const [y1, y2] = thirds(this.plot.yRange); this.$emit("y-cursor", { y1, y2 }); } },
    },
  },
  mounted() {
    this.y = { manual: false };
    this.timer = 0;
    this.controller = null;
    this.lastWidth = 0;
    this.x = this.view.x;
    this.plot = createWaveformPlot(this.$refs.plot, {
      onXRange: (min, max) => { if (max > min) this.$emit("x-range", [min, max]); },
      onYRange: (min, max) => { if (max > min) { this.y.manual = true; this.plot.setY(min, max); } },
      onFit: () => this.fit(),
      yPannable: () => this.y.manual,
      onHover: (t) => this.$emit("hover", t),
      onHot: (name) => this.$emit("hot", name),
      onCursorDrag: (name, value) => {
        if (name[0] === "x") this.$emit("x-cursor", { name, value });
        else this.$emit("y-cursor", { [name]: value });
      },
      onCursorRelease: (name) => { if (name[0] === "x") this.$emit("x-release"); },
      onAxisWidth: (px) => this.$emit("axis-width", px),
      // The label follows the plotting area's left edge; a narrower plotting area needs fewer samples.
      onLayout: (left, width) => {
        this.labelLeft = left;
        if (width > 0 && width !== this.lastWidth) { this.lastWidth = width; if (this.plot) this.schedule(); }
      },
    }, this.unit);
    if (this.axisWidth) this.plot.setAxisMin(this.axisWidth);
    this.plot.setOverlay(this.overlay);
    this.measureController = null;
    this.labelLeft = this.plot.plotLeft;
    this.resize = new ResizeObserver(() => {
      const width = this.plot.plotWidth;
      if (width > 0 && width !== this.lastWidth) { this.lastWidth = width; this.schedule(); }
    });
    this.resize.observe(this.$refs.plot);
    if (this.x) this.plot.setX(...this.x);
    this.adoptRun();
    this.schedule();
    if (this.measureKey) this.measure();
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
    fit() { this.y.manual = false; this.$emit("fit"); this.schedule(); },
    schedule() {
      clearTimeout(this.timer);
      this.timer = setTimeout(() => this.load(), FETCH_DEBOUNCE_MS);
    },
    async load() {
      const runId = this.runId;
      const range = this.view.x;
      const width = this.plot.plotWidth;
      if (!runId || !range || !(width > 0)) return;
      if (this.controller) this.controller.abort();
      const controller = new AbortController();
      this.controller = controller;
      const params = new URLSearchParams({ probe: this.tile.probe, kind: this.tile.probeKind, t0: String(range[0]), t1: String(range[1]), width: String(width) });
      try {
        const response = await fetch(`/api/runs/${runId}/waveform?${params}`, { signal: controller.signal });
        const data = await response.json().catch(() => ({}));
        if (!response.ok) { this.failure = response.status === 404 ? "gone" : (data.error || response.statusText); return; }
        this.failure = "";
        this.plot.setData(data.time, data.values);
        this.dataVersion += 1;
        if (!this.y.manual) {
          const inside = data.values.filter((_, i) => data.time[i] >= range[0] && data.time[i] <= range[1]);
          this.plot.setY(...fitRange(inside.length ? inside : data.values));
        }
      } catch (error) {
        if (error.name !== "AbortError") this.failure = error.message;
      } finally {
        if (this.controller === controller) this.controller = null;
      }
    },
    // The probe's value at t on the plotted data (approximate where the data is decimated).
    plotted(t) {
      void this.dataVersion;
      const [time, values] = this.plot ? this.plot.data : [[], []];
      return interpolate(time, values, t);
    },
    // Exact values at X1 and X2 and the gate statistics, from the server's full-resolution data.
    async measure() {
      const key = this.measureKey;
      const c = this.xCursors;
      if (!key || !c) return;
      if (this.measureController) this.measureController.abort();
      const controller = new AbortController();
      this.measureController = controller;
      const lo = Math.min(c.x1, c.x2);
      const hi = Math.max(c.x1, c.x2);
      const body = { probe: this.tile.probe, kind: this.tile.probeKind, times: [c.x1, c.x2], gate: lo < hi ? { t0: lo, t1: hi } : null, options: {} };
      try {
        const response = await fetch(`/api/runs/${this.runId}/measure`, {
          method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), signal: controller.signal,
        });
        const data = await response.json().catch(() => ({}));
        if (!response.ok) { this.measureError = data.error || response.statusText; return; }
        this.measureError = "";
        this.exact = { key, values: data.values.map((entry) => entry.value), gate: data.gate };
      } catch (error) {
        if (error.name !== "AbortError") this.measureError = error.message;
      } finally {
        if (this.measureController === controller) this.measureController = null;
      }
    },
    png(title) { return this.plot.toPng({ title }); },
  },
  template: `
    <div class="plot" ref="plot"></div>
    <div class="plot-label" :style="{ left: labelLeft + 'px' }"><span class="id">{{ plotId }}</span><span v-if="hoverText" class="hover">{{ hoverText }}</span></div>
    <slot name="notice"></slot>
    <div v-if="readout.length" class="readout">
      <span v-for="(item, i) in readout" :key="i" :class="item.cls"><b v-if="item.label">{{ item.label }}</b><template v-for="(f, j) in item.fields" :key="j"><template v-if="j">,</template><span class="f" :class="f.w">{{ f.text }}</span></template></span>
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
        <article class="tile" :class="{ moving: ws.isMoving(tile) }" :data-tile="tile.id" :style="{ flex: node.sizes[i] + ' 1 0px' }">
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
    addable: { type: Array, default: () => [] },
  },
  provide() { return { ws: this }; },
  // None of this is saved, so a reload starts each group unset with its cursors off.
  // views: x-group id -> { x: [min, max] | null, hover: t | null, hot: cursor name | null (the cursor under the
  //        pointer in any tile of the group), cursors: { shown, x1, x2 } | null, dragging: "x1" | "x2" | null }.
  // ycursors: tile id -> { shown, y1, y2 } (y1 and y2 are null until the plot places them).
  // fits: tile id -> count of Fit button presses, passed down so the tile also refits its voltage axis.
  // notices: tile id -> an export error to show in the tile.
  // axisNeeds: tile id -> the width in px its value-axis labels need.
  // barHeights: tile id -> the height of its side bar, to fold the controls that do not fit into "…".
  // resizing: the key of the divider being dragged ("<node key>:<index>"), or "".
  // drag: the tile being dragged, or null: { tileId, label, active (moved far enough), x, y (pointer),
  //       place (the offered place under the pointer, or null), overlay ({ left, top, width, height } in
  //       px within the workspace body, where a new area would go, or null) }.
  data() { return { resizing: "", views: {}, ycursors: {}, fits: {}, notices: {}, axisNeeds: {}, barHeights: {}, drag: null }; },
  computed: {
    tiles() { return allTiles(this.layout.root); },
    labels() { return groupLabels(this.layout); },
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
  },
  created() {
    this.plots = {};
    this.bars = {};
    this.barObserver = new ResizeObserver((entries) => {
      for (const entry of entries) this.barHeights[entry.target.dataset.tile] = entry.target.clientHeight;
    });
  },
  beforeUnmount() { this.barObserver.disconnect(); this.endDrag(); },
  methods: {
    studyOf(tile) { return this.studies.find((s) => s.id === tile.study); },
    tileTitle(tile) { const study = this.studyOf(tile); return study ? study.name || "Untitled" : "a removed study"; },
    // The tile's name in control labels: the probe for a waveform tile, the study's name for a values tile.
    tileName(tile) { return tile.kind === "waveform" ? tileLabel(tile) : this.tileTitle(tile); },
    statusOf(tile) { return this.statuses[tile.study] || "idle"; },
    resultOf(tile) { return this.results[tile.study]; },
    move(area, index, delta) { moveTile(area, index, delta); },
    close(area, index) { closeTile(this.layout, area, index); },
    add(event) {
      const entry = this.addable.find((a) => a.key === event.target.value);
      event.target.value = "";
      if (!entry) return;
      if (entry.probe === undefined) { if (!findTile(this.layout, entry.study)) addTile(this.layout, entry.study); }
      else if (!findWaveformTile(this.layout, entry.study, entry.probe, entry.kind)) addWaveformTiles(this.layout, entry.study, [{ probe: entry.probe, kind: entry.kind }]);
    },
    // Every waveform tile in an area draws its value axis as wide as the widest one there, so the
    // plots in the area line up; other areas keep their own width.
    axisWidthOf(area) {
      return Math.max(0, ...area.tiles.filter((tile) => tile.kind === "waveform").map((tile) => this.axisNeeds[tile.id] || 0));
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
      else this.ycursors[tile.id] = { shown: true, y1: null, y2: null };
    },
    moveY(tile, values) { const c = this.ycursors[tile.id]; if (c) Object.assign(c, values); },
    exportChoices(tile) {
      const choices = [["png", "PNG"], ["csv-visible", "CSV (visible range)"], ["csv-run", "CSV (whole run)"]];
      if (this.xShown(tile)) choices.push(["csv-gate", "CSV (X1–X2)"]);
      return choices;
    },
    async exportTile(tile, kind) {
      const result = this.resultOf(tile);
      const plot = this.plots[tile.id];
      if (!kind || !result || !result.run_id || !plot || !this.studyOf(tile)) return;
      delete this.notices[tile.id];
      try {
        if (kind === "png") {
          const study = this.studyOf(tile);
          const title = `${study.name || "Untitled"} (${study.type}) — ${tileLabel(tile)}`;
          download(await plot.png(title), exportName(study, tileLabel(tile), "png"));
          return;
        }
        const params = new URLSearchParams({ probe: tile.probe, kind: tile.probeKind });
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
        download(await response.blob(), exportName(this.studyOf(tile), tileLabel(tile), "csv"));
      } catch (error) {
        this.notices[tile.id] = `Export failed: ${error.message}`;
      }
    },
    groupChoices() { return [...Object.entries(this.labels), ["new", "New group"]]; },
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
        group: () => this.groupChoices().map(([group, label], j) => [`group:${group}`, group === "new" ? "New X-group" : `X-group ${label}`, { checked: group === tile.group, sep: j === 0 }]),
        fit: () => [["fit", "Fit", { sep: true }]],
        x: () => [["x", "X cursors", { checked: this.xShown(tile), disabled: !view || !view.x }]],
        y: () => [["y", "Y cursors", { checked: this.yShown(tile), disabled: !ok }]],
        export: () => this.exportChoices(tile).map(([kind, label], j) => [`export:${kind}`, `Export ${label}`, { disabled: !ok, sep: j === 0 }]),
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
      else if (action === "up") this.move(area, i, -1);
      else if (action === "down") this.move(area, i, 1);
      else if (action === "close") this.close(area, i);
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
      return runProbe(result, tile.probe, tile.probeKind) === null ? "absent" : "ok";
    },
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
      this.drag = { tileId: tile.id, label: this.dragLabel(tile), active: false, x: event.clientX, y: event.clientY, place: null, overlay: null };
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
    beginDrag() {
      const body = this.$refs.body;
      const rootEl = body.querySelector(":scope > .part");
      const toLocal = (r) => ({ left: r.left, top: r.top, right: r.right, bottom: r.bottom, width: r.width, height: r.height });
      const candidates = dropCandidates(this.layout.root, this.drag.tileId);
      const lookup = new Map(candidates.map((c) => [JSON.stringify(c.place), c.offer]));
      // row: the row split holding the area (its width and number of parts), for sizing the overlay.
      // The root is itself the area when the workspace is not split.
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
      this.geom = { body: body.getBoundingClientRect(), root: toLocal(rootEl.getBoundingClientRect()), areas, lookup, rootNode: this.layout.root };
      this.drag.active = true;
    },
    // The offered place under the pointer, or null: the workspace's edge bands, then each area's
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
        const root = applyDrop(this.layout.root, drag.tileId, drag.place);
        if (root) this.layout.root = root;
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
    <section class="workspace" :class="{ dragging: drag && drag.active }">
      <div class="panel-head ws-head">
        <span>Workspace</span>
        <span class="spacer"></span>
        <select v-if="addable.length" :value="''" @change="add($event)" aria-label="Add tile">
          <option value="" disabled selected>+ Add tile&hellip;</option>
          <option v-for="a in addable" :key="a.key" :value="a.key">{{ a.label }}</option>
        </select>
      </div>
      <div class="ws-body" ref="body">
        <div v-if="!layout.root" class="empty ws-empty">Run a study to show its results here.</div>
        <SplitView v-else :node="layout.root" class="ws-root">
          <template #tile="{ tile, area, index }">
            <nav class="tile-bar" :data-tile="tile.id" :ref="(el) => observeBar(tile.id, el)" :aria-label="'Controls of ' + tileName(tile)" @pointerdown="pressBar(tile, $event)">
              <span class="grip" role="img" :title="'Move ' + tileName(tile) + ': drag to another place'" :aria-label="'Move ' + tileName(tile)"><Icon name="drag_indicator"/></span>
              <span class="status" :class="statusOf(tile)" :title="statusOf(tile)"><Icon v-if="STATUS_ICON[statusOf(tile)]" :name="STATUS_ICON[statusOf(tile)]"/></span>
              <Menu v-if="shows(tile, 'group')" :text="labels[tile.group]" :items="groupChoices()" :selected="tile.group" title="X-group: tiles in a group share the time axis"
                    :label="'X-group of ' + tile.probe" @select="regroup(tile, $event)" />
              <button v-if="shows(tile, 'fit')" @click="pressFit(tile)" title="Fit: show the whole run" aria-label="Fit"><Icon name="fit_screen"/></button>
              <button v-if="shows(tile, 'x')" class="toggle" :class="{ on: xShown(tile) }" :disabled="!views[tile.group] || !views[tile.group].x" @click="toggleX(tile.group)"
                      :aria-pressed="xShown(tile)" title="X cursors X1 and X2, shared by the x-group" :aria-label="'X cursors of ' + tile.probe"><Icon name="width"/></button>
              <button v-if="shows(tile, 'y')" class="toggle" :class="{ on: yShown(tile) }" :disabled="waveState(tile) !== 'ok'" @click="toggleY(tile)"
                      :aria-pressed="yShown(tile)" title="Y cursors Y1 and Y2 for this tile" :aria-label="'Y cursors of ' + tile.probe"><Icon name="height"/></button>
              <Menu v-if="shows(tile, 'export')" icon="download" :items="exportChoices(tile)" :disabled="waveState(tile) !== 'ok'" title="Export" :label="'Export ' + tile.probe" @select="exportTile(tile, $event)" />
              <button v-if="shows(tile, 'up')" :disabled="index === 0" @click="move(area, index, -1)" title="Move up" aria-label="Move tile up"><Icon name="arrow_upward"/></button>
              <button v-if="shows(tile, 'down')" :disabled="index === area.tiles.length - 1" @click="move(area, index, 1)" title="Move down" aria-label="Move tile down"><Icon name="arrow_downward"/></button>
              <button v-if="shows(tile, 'close')" @click="close(area, index)" title="Close" :aria-label="'Close tile ' + tileTitle(tile)"><Icon name="close"/></button>
              <Menu v-if="folded(tile)" icon="more_horiz" :items="overflowItems(tile, area, index)" title="More controls" :label="'More controls of ' + tileName(tile)" @select="overflowPick(tile, area, index, $event)" />
            </nav>
            <div v-if="!studyOf(tile)" class="tile-body muted">This study is not in the config.</div>
            <div v-else-if="tile.kind === 'values'" class="tile-body">
              <div class="tile-title">{{ studyOf(tile).name || 'Untitled' }}<small>{{ studyOf(tile).type }}</small></div>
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
              <WaveformPlot v-if="views[tile.group]" :ref="(el) => setPlot(tile.id, el)"
                            :tile="tile" :study="studyOf(tile)" :result="resultOf(tile)" :view="views[tile.group]" :fit-signal="fits[tile.id] || 0" :ycursor="ycursors[tile.id]" :axis-width="axisWidthOf(area)" @axis-width="axisNeeds[tile.id] = $event"
                            @x-range="setX(tile.group, $event)" @fit="fitGroup(tile.group)" @hover="setHover(tile.group, $event)" @hot="setHot(tile.group, $event)"
                            @x-cursor="moveX(tile.group, $event)" @x-release="releaseX(tile.group)" @y-cursor="moveY(tile, $event)">
                <template #notice><div v-if="notices[tile.id] && waveState(tile) === 'ok'" class="notice errtext">{{ notices[tile.id] }}<button @click="dismiss(tile)" title="Dismiss" aria-label="Dismiss"><Icon name="close"/></button></div></template>
              </WaveformPlot>
              <div v-if="waveState(tile) === 'running'" class="state muted">Running&hellip;</div>
              <div v-else-if="waveState(tile) === 'idle'" class="state muted">Not run yet.</div>
              <div v-else-if="waveState(tile) === 'error'" class="state errtext">{{ resultOf(tile).error }}</div>
              <div v-else-if="waveState(tile) === 'absent'" class="state muted">{{ tileLabel(tile) }} is not in the latest run of {{ tileTitle(tile) }}.</div>
            </div>
          </template>
        </SplitView>
        <div v-if="drag && drag.overlay" class="drop-overlay" :style="{ left: drag.overlay.left + 'px', top: drag.overlay.top + 'px', width: drag.overlay.width + 'px', height: drag.overlay.height + 'px' }"></div>
      </div>
      <div v-if="drag && drag.active" class="drag-ghost" :style="{ left: drag.x + 12 + 'px', top: drag.y + 12 + 'px' }">{{ drag.label }}</div>
    </section>`,
  setup() { return { STATUS_ICON, PROBE_KINDS, UNIT }; },
};
