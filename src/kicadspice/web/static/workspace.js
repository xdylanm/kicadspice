// The results workspace: a layout model of tiles (plain functions, no DOM) and the components
// that render it. A tile refers to a study by id, so it is independent of the selection.
//
// layout = { version: 1, root: { type: "column", children: [tile, ...], sizes: [weight, ...] } }
// tile   = { id, kind: "values", study }
//        | { id, kind: "waveform", study, probe, group }   (group: x-group id; tiles in one group share time)
//
// `sizes` are flex weights, so tiles keep their proportions when the window is resized. Later
// changes add node types (rows, nested splits) and tile kinds; `version` lets them migrate. The
// waveform kind is additive, so layouts saved before it still load as version 1.
import { createWaveformPlot, fitRange, siFormat } from "./plot.js";

export const LAYOUT_VERSION = 1;
export const STATUS_ICON = { idle: "", running: "…", ok: "✓", error: "✗" };
const MIN_TILE_PX = 60;
const FETCH_DEBOUNCE_MS = 60;

export const formatVolts = (value) => (typeof value === "number" ? String(Number(value.toPrecision(6))) : String(value));

const newId = () => (window.crypto && crypto.randomUUID ? crypto.randomUUID() : `t${Date.now()}${Math.random().toString(16).slice(2)}`);
const isText = (v) => typeof v === "string";
const sameName = (a, b) => a.toLowerCase() === b.toLowerCase();

export function emptyLayout() {
  return { version: LAYOUT_VERSION, root: { type: "column", children: [], sizes: [] } };
}

// A tile in its stored form, or null when it cannot be read.
function readTile(tile) {
  if (!tile || !isText(tile.id) || !isText(tile.study)) return null;
  if (tile.kind === "values") return { id: tile.id, kind: "values", study: tile.study };
  if (tile.kind === "waveform" && isText(tile.probe) && isText(tile.group)) {
    return { id: tile.id, kind: "waveform", study: tile.study, probe: tile.probe, group: tile.group };
  }
  return null;
}

// A stored layout, or an empty one when it is missing, from another version, or malformed.
// Tiles that cannot be read are dropped; sizes that do not match the tiles are reset to equal.
export function parseLayout(value) {
  const root = value && value.version === LAYOUT_VERSION && value.root;
  if (!root || root.type !== "column" || !Array.isArray(root.children)) return emptyLayout();
  const kept = [];
  root.children.forEach((stored, i) => {
    const tile = readTile(stored);
    if (tile) kept.push({ tile, size: Array.isArray(root.sizes) ? root.sizes[i] : undefined });
  });
  const sizesOk = kept.every(({ size }) => typeof size === "number" && Number.isFinite(size) && size > 0);
  const layout = emptyLayout();
  layout.root.children = kept.map(({ tile }) => tile);
  layout.root.sizes = kept.map(({ size }) => (sizesOk ? size : 1));
  return layout;
}

// The values tile for a study (op results).
export const findTile = (layout, study) => layout.root.children.find((tile) => tile.kind === "values" && tile.study === study);
export const hasWaveformTiles = (layout, study) => layout.root.children.some((tile) => tile.kind === "waveform" && tile.study === study);
export const findWaveformTile = (layout, study, probe) => layout.root.children.find(
  (tile) => tile.kind === "waveform" && tile.study === study && sameName(tile.probe, probe));

// Append a tile at the bottom with an average share of the height.
export function addTile(layout, study, kind = "values", fields = {}) {
  const { children, sizes } = layout.root;
  const share = sizes.length ? sizes.reduce((a, b) => a + b, 0) / sizes.length : 1;
  const tile = { id: newId(), kind, study, ...fields };
  children.push(tile);
  sizes.push(share);
  return tile;
}

// One waveform tile per probe, in order, all in one new x-group.
export function addWaveformTiles(layout, study, probes) {
  const group = newId();
  return probes.map((probe) => addTile(layout, study, "waveform", { probe, group }));
}

// Move a tile into x-group `group`, or into a new group of its own when `group` is null.
export function setTileGroup(tile, group) { tile.group = group || newId(); }

// "X1", "X2", ... numbered by where each group first appears, top to bottom.
export function groupLabels(layout) {
  const labels = {};
  for (const tile of layout.root.children) {
    if (tile.kind === "waveform" && !(tile.group in labels)) labels[tile.group] = `X${Object.keys(labels).length + 1}`;
  }
  return labels;
}

export function closeTile(layout, index) {
  layout.root.children.splice(index, 1);
  layout.root.sizes.splice(index, 1);
}

// Move a tile up (delta -1) or down (+1); its height weight moves with it.
export function moveTile(layout, index, delta) {
  const { children, sizes } = layout.root;
  const to = index + delta;
  if (to < 0 || to >= children.length) return;
  [children[index], children[to]] = [children[to], children[index]];
  [sizes[index], sizes[to]] = [sizes[to], sizes[index]];
}

// Move `delta` weight from tile index+1 to tile index (negative moves it back), keeping both at
// least `minWeight` and their sum unchanged.
export function resizeNeighbours(layout, index, delta, minWeight, start) {
  const sizes = layout.root.sizes;
  const [a, b] = start || [sizes[index], sizes[index + 1]];
  const total = a + b;
  const next = Math.min(Math.max(a + delta, minWeight), total - minWeight);
  sizes[index] = next;
  sizes[index + 1] = total - next;
}

export function renameStudyTiles(layout, from, to) {
  for (const tile of layout.root.children) if (tile.study === from) tile.study = to;
}

// The summary entry for `probe` in a tran run result (probe names are case-insensitive).
const runProbe = (result, probe) => {
  if (!result || result.status !== "ok" || !result.probes) return null;
  const key = Object.keys(result.probes).find((name) => sameName(name, probe));
  return key === undefined ? null : key;
};

// The plot of one waveform tile. It owns the uPlot instance, its voltage-axis state and data
// fetching; the time range belongs to the x-group (`view.x`) and changes go through `x-range`.
const WaveformPlot = {
  props: { tile: Object, result: Object, view: Object, fitSignal: Number },
  emits: ["x-range", "fit"],
  data() { return { failure: "" }; },
  computed: {
    runId() { return runProbe(this.result, this.tile.probe) !== null ? this.result.run_id : null; },
  },
  watch: {
    runId() { this.failure = ""; this.adoptRun(); this.schedule(); },
    "view.x"(range) { if (range) { this.x = range; this.plot.setX(...range); this.schedule(); } },
    // Moved into a new group: it keeps showing the range it had.
    view(next) { if (!next.x) { if (this.x) this.$emit("x-range", this.x); else this.adoptRun(); } },
    fitSignal() { this.fit(); },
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
    });
    this.resize = new ResizeObserver(() => {
      const width = this.plot.plotWidth;
      if (width > 0 && width !== this.lastWidth) { this.lastWidth = width; this.schedule(); }
    });
    this.resize.observe(this.$refs.plot);
    if (this.x) this.plot.setX(...this.x);
    this.adoptRun();
    this.schedule();
  },
  beforeUnmount() {
    clearTimeout(this.timer);
    if (this.controller) this.controller.abort();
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
      const params = new URLSearchParams({ probe: this.tile.probe, t0: String(range[0]), t1: String(range[1]), width: String(width) });
      try {
        const response = await fetch(`/api/runs/${runId}/waveform?${params}`, { signal: controller.signal });
        const data = await response.json().catch(() => ({}));
        if (!response.ok) { this.failure = response.status === 404 ? "gone" : (data.error || response.statusText); return; }
        this.failure = "";
        this.plot.setData(data.time, data.values);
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
  },
  template: `
    <div class="plot" ref="plot"></div>
    <div v-if="failure === 'gone'" class="state muted">The run is no longer on the server; run the study again.</div>
    <div v-else-if="failure" class="state errtext">{{ failure }}</div>`,
};

export const Workspace = {
  components: { WaveformPlot },
  props: {
    layout: { type: Object, required: true },
    studies: { type: Array, required: true },
    statuses: { type: Object, required: true },
    results: { type: Object, required: true },
    addable: { type: Array, default: () => [] },
  },
  // views: x-group id -> { x: [min, max] | null }; not saved, so a reload starts each group unset.
  // fits: tile id -> count of Fit button presses, passed down so the tile also refits its voltage axis.
  data() { return { resizing: -1, views: {}, fits: {} }; },
  computed: {
    tiles() { return this.layout.root.children; },
    sizes() { return this.layout.root.sizes; },
    labels() { return groupLabels(this.layout); },
  },
  watch: {
    // Every group gets its view before the tiles that use it render.
    labels: {
      immediate: true,
      handler(labels) { for (const group of Object.keys(labels)) if (!this.views[group]) this.views[group] = { x: null }; },
    },
  },
  methods: {
    studyOf(tile) { return this.studies.find((s) => s.id === tile.study); },
    statusOf(tile) { return this.statuses[tile.study] || "idle"; },
    resultOf(tile) { return this.results[tile.study]; },
    move(index, delta) { moveTile(this.layout, index, delta); },
    close(index) { closeTile(this.layout, index); },
    add(event) {
      const entry = this.addable.find((a) => a.key === event.target.value);
      event.target.value = "";
      if (!entry) return;
      if (entry.probe === undefined) { if (!findTile(this.layout, entry.study)) addTile(this.layout, entry.study); }
      else if (!findWaveformTile(this.layout, entry.study, entry.probe)) addWaveformTiles(this.layout, entry.study, [entry.probe]);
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
    regroup(tile, event) {
      const value = event.target.value;
      setTileGroup(tile, value === "new" ? null : value);
    },
    waveState(tile) {
      const status = this.statusOf(tile);
      const result = this.resultOf(tile);
      if (status === "running") return "running";
      if (!result) return "idle";
      if (result.status !== "ok") return "error";
      return runProbe(result, tile.probe) === null ? "absent" : "ok";
    },
    // Drag the divider below tile `index`: convert pixels to weight using the current heights.
    startResize(index, event) {
      const body = this.$refs.body;
      const tileEls = body.querySelectorAll(":scope > .tile");
      const px = Array.from(tileEls).reduce((sum, el) => sum + el.getBoundingClientRect().height, 0);
      const weight = this.sizes.reduce((a, b) => a + b, 0);
      if (!px || !weight) return;
      const perPx = weight / px;
      const startY = event.clientY;
      const start = [this.sizes[index], this.sizes[index + 1]];
      const minWeight = Math.min(MIN_TILE_PX * perPx, (start[0] + start[1]) / 2);
      this.resizing = index;
      const onMove = (e) => resizeNeighbours(this.layout, index, (e.clientY - startY) * perPx, minWeight, start);
      const onUp = () => {
        this.resizing = -1;
        window.removeEventListener("mousemove", onMove);
        window.removeEventListener("mouseup", onUp);
      };
      window.addEventListener("mousemove", onMove);
      window.addEventListener("mouseup", onUp);
    },
    formatVolts,
    siFormat,
  },
  template: `
    <section class="workspace">
      <div class="panel-head ws-head">
        <span>Workspace</span>
        <span class="spacer"></span>
        <select v-if="addable.length" :value="''" @change="add($event)" aria-label="Add tile">
          <option value="" disabled selected>+ Add tile&hellip;</option>
          <option v-for="a in addable" :key="a.key" :value="a.key">{{ a.label }}</option>
        </select>
      </div>
      <div class="ws-body" ref="body">
        <div v-if="!tiles.length" class="empty ws-empty">Run a study to show its results here.</div>
        <template v-for="(tile, i) in tiles" :key="tile.id">
          <div v-if="i > 0" class="tile-divider" :class="{ drag: resizing === i - 1 }" @mousedown.prevent="startResize(i - 1, $event)"></div>
          <article class="tile" :style="{ flex: sizes[i] + ' 1 0px' }">
            <header class="tile-head">
              <span class="status" :class="statusOf(tile)" :title="statusOf(tile)">{{ STATUS_ICON[statusOf(tile)] }}</span>
              <span class="label">{{ studyOf(tile) ? (studyOf(tile).name || tile.study) : 'Removed study' }}<small>{{ tile.study }}</small><span v-if="tile.kind === 'waveform'" class="probe">{{ tile.probe }}</span></span>
              <template v-if="tile.kind === 'waveform'">
                <select class="group" :value="tile.group" @change="regroup(tile, $event)" :title="'X-group: tiles in a group share the time axis'" :aria-label="'X-group of ' + tile.probe">
                  <option v-for="(label, group) in labels" :key="group" :value="group">{{ label }}</option>
                  <option value="new">New group</option>
                </select>
                <button @click="pressFit(tile)" title="Fit: show the whole run" aria-label="Fit">Fit</button>
              </template>
              <button :disabled="i === 0" @click="move(i, -1)" :title="'Move up'" aria-label="Move tile up">&#9650;</button>
              <button :disabled="i === tiles.length - 1" @click="move(i, 1)" :title="'Move down'" aria-label="Move tile down">&#9660;</button>
              <button @click="close(i)" :title="'Close'" :aria-label="'Close tile ' + tile.study">&times;</button>
            </header>
            <div v-if="!studyOf(tile)" class="tile-body muted">Study '{{ tile.study }}' is not in the config.</div>
            <div v-else-if="tile.kind === 'values'" class="tile-body">
              <div v-if="statusOf(tile) === 'running'" class="muted">Running&hellip;</div>
              <table v-else-if="resultOf(tile) && resultOf(tile).status === 'ok' && !resultOf(tile).run_id" class="results">
                <thead><tr><th>Net</th><th>Voltage (V)</th></tr></thead>
                <tbody>
                  <tr v-for="(value, net) in resultOf(tile).probes" :key="net"><td>{{ net }}</td><td class="num">{{ formatVolts(value) }}</td></tr>
                  <tr v-if="!Object.keys(resultOf(tile).probes).length"><td colspan="2" class="muted">No probes.</td></tr>
                </tbody>
              </table>
              <div v-else-if="resultOf(tile) && resultOf(tile).status !== 'ok'" class="errtext">{{ resultOf(tile).error }}</div>
              <div v-else-if="resultOf(tile)" class="muted">This study's results are waveforms; add a waveform tile for one of its probes.</div>
              <div v-else class="muted">Not run yet.</div>
            </div>
            <div v-else class="tile-body wave">
              <WaveformPlot v-if="views[tile.group]" :tile="tile" :result="resultOf(tile)" :view="views[tile.group]" :fit-signal="fits[tile.id] || 0"
                            @x-range="setX(tile.group, $event)" @fit="fitGroup(tile.group)" />
              <div v-if="waveState(tile) === 'running'" class="state muted">Running&hellip;</div>
              <div v-else-if="waveState(tile) === 'idle'" class="state muted">Not run yet.</div>
              <div v-else-if="waveState(tile) === 'error'" class="state errtext">{{ resultOf(tile).error }}</div>
              <div v-else-if="waveState(tile) === 'absent'" class="state muted">{{ tile.probe }} is not in the latest run of {{ tile.study }}.</div>
            </div>
          </article>
        </template>
      </div>
    </section>`,
  setup() { return { STATUS_ICON }; },
};
