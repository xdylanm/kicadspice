// The results workspace: a layout model of tiles (plain functions, no DOM) and the component
// that renders it. A tile refers to a study by id, so it is independent of the selection.
//
// layout = { version: 1, root: { type: "column", children: [tile, ...], sizes: [weight, ...] } }
// tile   = { id, kind: "values", study: "<study id>" }
//
// `sizes` are flex weights, so tiles keep their proportions when the window is resized. Later
// changes add node types (rows, nested splits) and tile kinds; `version` lets them migrate.

export const LAYOUT_VERSION = 1;
export const STATUS_ICON = { idle: "", running: "…", ok: "✓", error: "✗" };
const TILE_KINDS = new Set(["values"]);
const MIN_TILE_PX = 60;

export const formatVolts = (value) => (typeof value === "number" ? String(Number(value.toPrecision(6))) : String(value));

const newTileId = () => (window.crypto && crypto.randomUUID ? crypto.randomUUID() : `t${Date.now()}${Math.random().toString(16).slice(2)}`);

export function emptyLayout() {
  return { version: LAYOUT_VERSION, root: { type: "column", children: [], sizes: [] } };
}

// A stored layout, or an empty one when it is missing, from another version, or malformed.
// Tiles that cannot be read are dropped; sizes that do not match the tiles are reset to equal.
export function parseLayout(value) {
  const root = value && value.version === LAYOUT_VERSION && value.root;
  if (!root || root.type !== "column" || !Array.isArray(root.children)) return emptyLayout();
  const kept = [];
  root.children.forEach((tile, i) => {
    if (tile && typeof tile.id === "string" && typeof tile.study === "string" && TILE_KINDS.has(tile.kind)) {
      const size = Array.isArray(root.sizes) ? root.sizes[i] : undefined;
      kept.push({ tile: { id: tile.id, kind: tile.kind, study: tile.study }, size });
    }
  });
  const sizesOk = kept.every(({ size }) => typeof size === "number" && Number.isFinite(size) && size > 0);
  const layout = emptyLayout();
  layout.root.children = kept.map(({ tile }) => tile);
  layout.root.sizes = kept.map(({ size }) => (sizesOk ? size : 1));
  return layout;
}

export const findTile = (layout, study) => layout.root.children.find((tile) => tile.study === study);

// Append a tile at the bottom with an average share of the height.
export function addTile(layout, study, kind = "values") {
  const { children, sizes } = layout.root;
  const share = sizes.length ? sizes.reduce((a, b) => a + b, 0) / sizes.length : 1;
  const tile = { id: newTileId(), kind, study };
  children.push(tile);
  sizes.push(share);
  return tile;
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

export const Workspace = {
  props: {
    layout: { type: Object, required: true },
    studies: { type: Array, required: true },
    statuses: { type: Object, required: true },
    results: { type: Object, required: true },
    addable: { type: Array, default: () => [] },
  },
  data() { return { resizing: -1 }; },
  computed: {
    tiles() { return this.layout.root.children; },
    sizes() { return this.layout.root.sizes; },
  },
  methods: {
    studyOf(tile) { return this.studies.find((s) => s.id === tile.study); },
    statusOf(tile) { return this.statuses[tile.study] || "idle"; },
    resultOf(tile) { return this.results[tile.study]; },
    move(index, delta) { moveTile(this.layout, index, delta); },
    close(index) { closeTile(this.layout, index); },
    add(event) {
      const study = event.target.value;
      event.target.value = "";
      if (study && !findTile(this.layout, study)) addTile(this.layout, study);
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
  },
  template: `
    <section class="workspace">
      <div class="panel-head ws-head">
        <span>Workspace</span>
        <span class="spacer"></span>
        <select v-if="addable.length" :value="''" @change="add($event)" aria-label="Add tile">
          <option value="" disabled selected>+ Add tile&hellip;</option>
          <option v-for="s in addable" :key="s.id" :value="s.id">{{ s.name || s.id }} ({{ s.id }})</option>
        </select>
      </div>
      <div class="ws-body" ref="body">
        <div v-if="!tiles.length" class="empty ws-empty">Run a study to show its results here.</div>
        <template v-for="(tile, i) in tiles" :key="tile.id">
          <div v-if="i > 0" class="tile-divider" :class="{ drag: resizing === i - 1 }" @mousedown.prevent="startResize(i - 1, $event)"></div>
          <article class="tile" :style="{ flex: sizes[i] + ' 1 0px' }">
            <header class="tile-head">
              <span class="status" :class="statusOf(tile)" :title="statusOf(tile)">{{ STATUS_ICON[statusOf(tile)] }}</span>
              <span class="label">{{ studyOf(tile) ? (studyOf(tile).name || tile.study) : 'Removed study' }}<small>{{ tile.study }}</small></span>
              <button :disabled="i === 0" @click="move(i, -1)" :title="'Move up'" aria-label="Move tile up">&#9650;</button>
              <button :disabled="i === tiles.length - 1" @click="move(i, 1)" :title="'Move down'" aria-label="Move tile down">&#9660;</button>
              <button @click="close(i)" :title="'Close'" :aria-label="'Close tile ' + tile.study">&times;</button>
            </header>
            <div class="tile-body">
              <div v-if="!studyOf(tile)" class="muted">Study '{{ tile.study }}' is not in the config.</div>
              <template v-else-if="tile.kind === 'values'">
                <div v-if="statusOf(tile) === 'running'" class="muted">Running&hellip;</div>
                <table v-else-if="resultOf(tile) && resultOf(tile).status === 'ok'" class="results">
                  <thead><tr><th>Net</th><th>Voltage (V)</th></tr></thead>
                  <tbody>
                    <tr v-for="(value, net) in resultOf(tile).probes" :key="net"><td>{{ net }}</td><td class="num">{{ formatVolts(value) }}</td></tr>
                    <tr v-if="!Object.keys(resultOf(tile).probes).length"><td colspan="2" class="muted">No probes.</td></tr>
                  </tbody>
                </table>
                <div v-else-if="resultOf(tile)" class="errtext">{{ resultOf(tile).error }}</div>
                <div v-else class="muted">Not run yet.</div>
              </template>
            </div>
          </article>
        </template>
      </div>
    </section>`,
  setup() { return { STATUS_ICON }; },
};
