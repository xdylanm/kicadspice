// Study editors: the suggestion combo box and the editing logic for probes, parameters and
// test-harness sources. The markup lives in the App template; this module holds the behaviour.
import { computed, ref, toRaw } from "./vendor/vue.esm-browser.prod.js";
import { Icon } from "./icons.js";
import { stimulusSummary, parsePwlText } from "./stimulus.js";
import { PROBE_KINDS, editableProbes, probesOf } from "./probes.js";

// Text input with a suggestion list anchored directly beneath it. Any text is accepted; the
// list only offers `options` that match what was typed. Emits `commit` with the chosen or typed
// text (Enter, picking an item, and blur when `commitOnBlur`) and, as a second argument, the
// value the input held when it gained focus (or since the last commit), "" if it never had focus.
export const Combo = {
  props: { modelValue: { type: String, default: "" }, options: { type: Array, default: () => [] }, placeholder: String, label: String, commitOnBlur: Boolean,
    // Table cells: a blank commit is meaningful (it removes), and Escape shows the stored value again.
    commitEmpty: Boolean, revertOnEscape: Boolean },
  emits: ["update:modelValue", "commit"],
  // `activeBy`: whether the highlighted item was reached by "key" or "mouse". `maxWidth`, `maxHeight`
  // and `up` (open above the input): the list's fit inside the panel that would clip it. `tip`: the full text of a
  // highlighted item the list elides, shown over it after a dwell.
  data() { return { open: false, typed: false, active: -1, activeBy: "key", draft: null, focusValue: "", maxWidth: null, maxHeight: null, up: false, tip: null }; },
  computed: {
    // What the input shows: the text being typed, which a one-way bound parent need not echo back.
    text() { return this.draft ?? this.modelValue; },
    // Until the user types, show every option (so a filled field can be re-picked).
    filtered() {
      const needle = this.typed ? this.text.trim().toLowerCase() : "";
      return this.options.filter((option) => option.toLowerCase().includes(needle));
    },
    shown() { return this.open && this.filtered.length > 0; },
  },
  watch: {
    shown(now) { this.hideTip(); if (now) this.$nextTick(this.fitBox); },
    active() {
      this.hideTip();
      this.$nextTick(() => {
        const item = this.activeItem();
        if (!item) return;
        if (this.activeBy === "key") this.scrollToItem(item);
        // Elided items show their full text after a dwell: short under the mouse, 2 s from the keyboard.
        if (item.scrollWidth > item.clientWidth) this.tipTimer = setTimeout(() => this.showTip(item), this.activeBy === "key" ? 2000 : 500);
      });
    },
  },
  beforeUnmount() { clearTimeout(this.tipTimer); },
  methods: {
    activeItem() { return this.$refs.list ? this.$refs.list.children[this.active] : undefined; },
    // Keep the keyboard-highlighted item inside the list's visible area.
    scrollToItem(item) {
      const list = this.$refs.list;
      if (item.offsetTop < list.scrollTop) list.scrollTop = item.offsetTop;
      else if (item.offsetTop + item.offsetHeight > list.scrollTop + list.clientHeight) list.scrollTop = item.offsetTop + item.offsetHeight - list.clientHeight;
    },
    // Fit the list inside the nearest ancestor that clips overflow (else the window): cap its width
    // at that box's right edge, and open it upwards when it does not fit below and there is more room above.
    fitBox() {
      const list = this.$refs.list;
      if (!list) return;
      let clip = this.$el.parentElement;
      const clips = (el) => { const s = getComputedStyle(el); return s.overflowX !== "visible" || s.overflowY !== "visible"; };
      while (clip && clip !== document.body && !clips(clip)) clip = clip.parentElement;
      let box = { left: 0, top: 0, right: document.documentElement.clientWidth, bottom: document.documentElement.clientHeight };
      if (clip && clip !== document.body) {
        const r = clip.getBoundingClientRect();
        box = { left: r.left + clip.clientLeft, top: r.top + clip.clientTop };
        box.right = box.left + clip.clientWidth;
        box.bottom = box.top + clip.clientHeight;
      }
      this.maxWidth = Math.max(box.right - list.getBoundingClientRect().left - 4, this.$el.offsetWidth);
      const input = this.$el.getBoundingClientRect();
      const below = box.bottom - input.bottom - 6, above = input.top - box.top - 6;
      const tall = Math.min(list.scrollHeight + 2, 220);
      this.up = tall > below && above > below;
      this.maxHeight = Math.max(Math.min(220, this.up ? above : below), 60);
    },
    showTip(item) {
      const box = item.getBoundingClientRect();
      this.tip = { text: item.textContent, left: box.left, top: box.top, minWidth: box.width };
    },
    hideTip() { clearTimeout(this.tipTimer); this.tip = null; },
    hover(i) { if (this.active !== i) { this.activeBy = "mouse"; this.active = i; } },
    onInput(event) { this.hideTip(); this.typed = true; this.active = -1; this.open = true; this.draft = event.target.value; this.$emit("update:modelValue", event.target.value); },
    onFocus() { this.typed = false; this.open = true; this.focusValue = this.modelValue; },
    commit(text) { const was = this.focusValue; this.focusValue = text; this.$emit("commit", text, was); },
    onBlur() { this.open = false; const text = this.text.trim(); this.draft = null; if (this.commitOnBlur && (text || this.commitEmpty)) this.commit(text); },
    pick(option) { this.draft = null; this.open = false; this.typed = false; this.active = -1; this.$emit("update:modelValue", option); this.commit(option); },
    onKey(event) {
      const count = this.filtered.length;
      if (event.key === "ArrowDown" || event.key === "ArrowUp") {
        event.preventDefault();
        if (!count) return;
        this.open = true;
        this.activeBy = "key";
        const step = event.key === "ArrowDown" ? 1 : -1;
        this.active = (this.active + step + count) % count;
      } else if (event.key === "Enter") {
        event.preventDefault();
        if (this.open && this.active >= 0 && this.filtered[this.active] !== undefined) this.pick(this.filtered[this.active]);
        else { this.open = false; const text = this.text.trim(); this.draft = null; if (text || this.commitEmpty) this.commit(text); }
      } else if (event.key === "Escape") {
        this.open = false;
        if (this.revertOnEscape) { this.hideTip(); this.draft = null; this.typed = false; this.active = -1; }
      }
    },
  },
  template: `
    <span class="combo">
      <input :value="text" :placeholder="placeholder" :aria-label="label" autocomplete="off" role="combobox"
             :aria-expanded="open && filtered.length > 0" @input="onInput" @focus="onFocus" @blur="onBlur" @keydown="onKey">
      <!-- tabindex -1: a list long enough to scroll is otherwise a keyboard-focusable scroller, so Tab would
           land on it, the input's blur would remove it, and focus would drop to the page (issue #18).
           mousedown.prevent keeps focus in the input when the list's scrollbar is used. -->
      <ul v-if="shown" ref="list" class="combo-list" role="listbox" tabindex="-1" @mousedown.prevent
          :class="{ up }" :style="maxWidth ? { maxWidth: maxWidth + 'px', maxHeight: maxHeight + 'px' } : null" @scroll="hideTip" @mouseleave="hideTip">
        <li v-for="(option, i) in filtered" :key="option" role="option" :class="{ active: i === active }"
            @mousedown.prevent="pick(option)" @mousemove="hover(i)">{{ option }}</li>
      </ul>
      <!-- In body so no panel clips it; it lies over its item and lets clicks through to it. -->
      <Teleport to="body">
        <div v-if="tip" class="combo-tip" aria-hidden="true"
             :style="{ left: tip.left + 'px', top: tip.top + 'px', minWidth: tip.minWidth + 'px', maxWidth: 'calc(100vw - ' + (tip.left + 8) + 'px)' }">{{ tip.text }}</div>
      </Teleport>
    </span>`,
};

// Autopopulation helpers (pure). `values` is a part's netlist settings, name -> text as written.
// Adds the settings the params lack (names matched case-insensitively; the blank "" row blocks
// nothing); never overwrites or deletes. Returns the names added.
export function autopopulate(parameter, values) {
  const have = Object.keys(parameter.params || {}).filter((k) => k !== "").map((k) => k.toLowerCase());
  const added = Object.entries(values).filter(([name]) => !have.includes(name.toLowerCase()));
  if (!added.length) return [];
  if (!parameter.params) parameter.params = {};
  for (const [name, text] of added) parameter.params[name] = text;
  return added.map(([name]) => name);
}

// The params an entry would have after a reset: exactly the netlist's names, order and settings.
export function resetParams(values) { return { ...values }; }

// True when `params` already equals `values` in keys, order and settings.
export function sameParams(params, values) {
  const a = Object.entries(params || {});
  const b = Object.entries(values);
  return a.length === b.length && a.every(([k, v], i) => k === b[i][0] && v === b[i][1]);
}

// --- blank parameters (issue #15) ---
// A param row (name = setting) or a .param entry with both halves blank is ignored: it is left
// out of what is saved but stays on screen. One with only one half filled is incomplete: the
// blank half is highlighted, and saving fails with an error that names the entry and the param.
const isBlank = (v) => v === undefined || v === null || String(v).trim() === "";
export const missingName = (name, setting) => isBlank(name) && !isBlank(setting);
export const missingSetting = (name, setting) => !isBlank(name) && isBlank(setting);
const NAME_KEYS = ["ref", "model", "param"];
// A ref or model entry that sets nothing (no value, dc, ac or non-blank param) is ignored too.
function setsNothing(entry) {
  if ("param" in entry) return isBlank(entry.param) && isBlank(entry.value);
  return Object.entries(entry).every(([k, v]) => NAME_KEYS.includes(k) || isBlank(v));
}
// A copy of `config` without the ignored rows, for saving; `config` itself is not changed.
export function withoutBlankParameters(config) {
  const copy = JSON.parse(JSON.stringify(config));
  for (const study of copy.studies || []) {
    if (!Array.isArray(study.parameters)) continue;
    const kept = [];
    for (const entry of study.parameters) {
      if (entry === null || typeof entry !== "object" || Array.isArray(entry)) { kept.push(entry); continue; }
      if (entry.params && typeof entry.params === "object" && !Array.isArray(entry.params)) {
        for (const [name, setting] of Object.entries(entry.params)) if (isBlank(name) && isBlank(setting)) delete entry.params[name];
        if (!Object.keys(entry.params).length) delete entry.params;
      }
      if (!setsNothing(entry)) kept.push(entry);
    }
    if (kept.length) study.parameters = kept; else delete study.parameters;
  }
  return copy;
}

// --- copying probes, parameters and sources between studies ---
// Pure merges into a study (unsaved edits); the caller passes copies, so nothing stays linked.
const lowered = (text) => String(text).toLowerCase(); // SPICE names are case-insensitive

// Appends `from`'s probes that `study` lacks, per kind, in order. Never asks: a probe is only a name.
export function mergeProbes(study, from) {
  for (const kind of PROBE_KINDS) {
    const incoming = probesOf(from, kind);
    if (!incoming.length) continue;
    const list = editableProbes(study, kind);
    for (const probe of incoming) if (!list.some((p) => lowered(p) === lowered(probe))) list.push(probe);
  }
}

// --- probe table edits ---
// Pure list operations for the probe tables. Each trims `text`, compares names case-insensitively
// and returns what happened; the list changes only on "changed" or "removed".
const clashesWith = (list, text, skip) => list.some((p, i) => i !== skip && lowered(p) === lowered(text));

// Renames the probe at `index` in place; an empty name removes it.
export function renameProbe(list, index, text) {
  const name = String(text ?? "").trim();
  if (!name) { list.splice(index, 1); return "removed"; }
  if (name === list[index]) return "same";
  if (clashesWith(list, name, index)) return "duplicate";
  list[index] = name;
  return "changed";
}

// Inserts a probe before `index` (`list.length` appends); an empty name changes nothing.
export function insertProbe(list, index, text) {
  const name = String(text ?? "").trim();
  if (!name) return "empty";
  if (clashesWith(list, name, -1)) return "duplicate";
  list.splice(index, 0, name);
  return "changed";
}

export const duplicateProbeMessage = (name, kind) => `${String(name).trim()} is already a ${kind} probe`;

// What a parameters entry targets ("ref:r1", "model:__rv1", "param:r_base"), or null while unnamed.
// The kind is decided as the editor decides it (model, then .param, else a component ref).
const entryKind = (entry) => ("model" in entry ? "model" : "param" in entry ? "param" : "ref");
export function parameterKey(entry) {
  if (!entry || typeof entry !== "object" || Array.isArray(entry)) return null;
  const kind = entryKind(entry);
  const name = entry[kind];
  return typeof name === "string" && name.trim() ? `${kind}:${lowered(name.trim())}` : null;
}
const parameterLabel = (entry) => ({ model: "model ", param: ".param ", ref: "" })[entryKind(entry)] + entry[entryKind(entry)];
// The entries a study can give: those that name their target.
export const copyableParameters = (study) => (Array.isArray(study.parameters) ? study.parameters.filter((p) => parameterKey(p) !== null) : []);
// Labels of the existing entries that copies would clash with, as written in `list`.
export function parameterClashes(list, incoming) {
  const labels = [];
  for (const entry of incoming) {
    const existing = list.find((p) => parameterKey(p) === parameterKey(entry));
    if (existing && !labels.includes(parameterLabel(existing))) labels.push(parameterLabel(existing));
  }
  return labels;
}
// Appends entries that clash with nothing; a clashing one is dropped ("skip") or replaces the
// existing entry in place ("overwrite"). Entries are merged one at a time against the list as it stands.
export function mergeParameters(list, incoming, mode) {
  for (const entry of incoming) {
    const at = list.findIndex((p) => parameterKey(p) === parameterKey(entry));
    if (at < 0) list.push(entry);
    else if (mode === "overwrite") list[at] = entry;
  }
}

// Sources clash by exact name; "both" appends the copy as <name>_copyN (lowest N free).
export const sourceClashes = (list, incoming) => incoming.filter((s) => list.some((t) => t.name === s.name)).map((s) => s.name);
export function mergeSources(list, incoming, mode) {
  for (const source of incoming) {
    const at = list.findIndex((s) => s.name === source.name);
    if (at < 0) { list.push(source); continue; }
    if (mode === "overwrite") list[at] = source;
    else if (mode === "both") {
      let n = 1;
      while (list.some((s) => s.name === `${source.name}_copy${n}`)) n++;
      source.name = `${source.name}_copy${n}`;
      list.push(source);
    }
  }
}

// --- section summaries (config panel title bars) ---
// Short text describing a section's current contents; a missing analysis value shows as "?".
const shown = (value) => (value === undefined || value === null || value === "" ? "?" : String(value));
// The analysis line as the run writes it (see tran_directive / the .ac line in cli.py).
export function analysisSummary(study) {
  const a = (study && study.analysis) || {};
  if (study.type === "ac") return `.ac ${shown(a.variation)} ${shown(a.points)} ${shown(a.fstart)} ${shown(a.fstop)}`;
  let text = `.tran ${shown(a.tstep)} ${shown(a.tstop)}`;
  if (a.tstart !== undefined && a.tstart !== null && a.tstart !== "") text += ` ${a.tstart}`;
  if (a.uic === true) text += " uic";
  return text;
}
export function probesSummary(study) {
  const v = probesOf(study, "voltage").length;
  const i = probesOf(study, "current").length;
  return `(${v}V, ${i}I)`;
}
export const parametersSummary = (study) => `(${copyableParameters(study).length})`;
export const sourcesSummary = (study) => `(${Array.isArray(study.sources) ? study.sources.length : 0})`;

// "Copy … from…": an icon button whose menu lists the other studies that have something to
// copy, each with a count of it. `candidates`: [{ id, name, count }]; choosing one emits its id.
// The menu lives in <body> (position: fixed), so the panel's scrolling never clips it; it closes
// on an outside click, a scroll outside it, a resize, Escape (focus back on the button) or Tab.
const MENU_ROW = 26, MENU_MAX = 260;
export const CopyFrom = {
  components: { Icon },
  props: { label: String, candidates: { type: Array, default: () => [] } },
  emits: ["pick"],
  data() { return { open: false, active: 0, pos: null }; },
  computed: {
    name() { return `${this.label}\u2026`; },
    menuStyle() {
      if (!this.pos) return null;
      const px = (v) => (v === null ? "auto" : `${v}px`);
      return { left: "auto", right: px(this.pos.right), top: px(this.pos.top), bottom: px(this.pos.bottom),
        maxWidth: px(this.pos.maxWidth), maxHeight: px(this.pos.maxHeight) };
    },
  },
  watch: { "candidates.length"(n) { if (!n) this.close(false); } },
  beforeUnmount() { this.close(false); },
  methods: {
    toggle() { if (this.open) this.close(true); else this.openMenu(); },
    openMenu() {
      const button = this.$refs.button;
      if (!button || !this.candidates.length) return;
      const b = button.getBoundingClientRect();
      const width = document.documentElement.clientWidth, height = document.documentElement.clientHeight;
      const below = height - b.bottom - 8, above = b.top - 8;
      const tall = Math.min(this.candidates.length * MENU_ROW + 8, MENU_MAX);
      const up = tall > below && above > below;
      this.pos = { right: width - b.right, top: up ? null : b.bottom + 2, bottom: up ? height - b.top + 2 : null,
        maxWidth: Math.max(b.right - 8, 120), maxHeight: Math.max(Math.min(MENU_MAX, up ? above : below), 60) };
      this.active = 0;
      this.open = true;
      document.addEventListener("mousedown", this.onOutside, true);
      window.addEventListener("scroll", this.onScroll, true);
      window.addEventListener("resize", this.onResize);
      this.$nextTick(this.focusActive);
    },
    close(refocus) {
      if (!this.open) return;
      this.open = false;
      document.removeEventListener("mousedown", this.onOutside, true);
      window.removeEventListener("scroll", this.onScroll, true);
      window.removeEventListener("resize", this.onResize);
      if (refocus && this.$refs.button) this.$refs.button.focus();
    },
    onOutside(event) {
      const inside = (el) => el && el.contains(event.target);
      if (!inside(this.$refs.menu) && !inside(this.$refs.button)) this.close(false);
    },
    onScroll(event) { if (!(this.$refs.menu && this.$refs.menu.contains(event.target))) this.close(false); },
    onResize() { this.close(false); },
    focusActive() {
      const items = this.$refs.menu ? this.$refs.menu.querySelectorAll('[role="menuitem"]') : [];
      if (items[this.active]) items[this.active].focus();
    },
    activate(i) { this.active = i; this.focusActive(); },
    onKey(event) {
      const last = this.candidates.length - 1;
      const keys = {
        ArrowDown: () => this.activate(this.active >= last ? 0 : this.active + 1),
        ArrowUp: () => this.activate(this.active <= 0 ? last : this.active - 1),
        Home: () => this.activate(0),
        End: () => this.activate(last),
        Enter: () => this.choose(this.active),
        " ": () => this.choose(this.active),
        Escape: () => this.close(true),
      };
      if (event.key === "Tab") { this.close(false); return; }
      if (keys[event.key]) { event.preventDefault(); keys[event.key](); }
    },
    choose(i) {
      const chosen = this.candidates[i];
      this.close(true);
      if (chosen) this.$emit("pick", chosen.id);
    },
  },
  template: `<span v-if="candidates.length" class="copy-from">
      <button ref="button" type="button" class="icon-button" :title="name" :aria-label="name" aria-haspopup="menu"
              :aria-expanded="open" @click="toggle" @keydown.down.prevent="openMenu"><Icon name="content_copy"/></button>
      <Teleport to="body">
        <ul v-if="open" ref="menu" class="combo-list copy-menu" role="menu" :aria-label="name" :style="menuStyle" @keydown="onKey">
          <li v-for="(c, i) in candidates" :key="c.id" role="menuitem" tabindex="-1" :class="{ active: i === active }"
              :title="c.name + ' (' + c.count + ')'" @click="choose(i)" @mousemove="i !== active && activate(i)">{{ c.name }} ({{ c.count }})</li>
        </ul>
      </Teleport>
    </span>`,
};

// A config panel section: a title bar (expand/collapse toggle, title, muted summary, actions slot)
// over a body. Collapsed state belongs to the App (remembered per browser); this emits `toggle`.
export const ConfigSection = {
  components: { Icon },
  props: { id: { type: String, required: true }, title: { type: String, required: true }, summary: { type: String, default: "" }, collapsed: Boolean },
  emits: ["toggle"],
  computed: { toggleName() { return `${this.collapsed ? "Expand" : "Collapse"} ${this.title}`; } },
  template: `<section class="config-section" :class="{ collapsed }">
      <h3 class="section-bar">
        <button type="button" class="section-toggle" :aria-expanded="!collapsed" :aria-controls="'section-' + id"
                :aria-label="toggleName" :title="toggleName" @click="$emit('toggle', id)"><Icon :name="collapsed ? 'expand_circle_down' : 'expand_circle_up'"/></button>
        <span class="section-title">{{ title }}</span>
        <span class="section-summary" :title="summary">{{ summary }}</span>
        <span class="section-actions"><slot name="actions"></slot></span>
      </h3>
      <div v-show="!collapsed" :id="'section-' + id" class="section-body"><slot></slot></div>
    </section>`,
};

// One kind's probes as a table: an editable cell and a remove button per probe, then a blank row
// that appends. Hovering the boundary above a row shows an insertion bar whose bubble opens a blank
// row there. `probes` is read-only here; every change is emitted as `edit(fn)`, where `fn(list)`
// replaces the contents of the study's editable list, so nothing changes until a commit does.
export const ProbeTable = {
  components: { Combo, Icon },
  props: { kind: { type: String, required: true }, title: { type: String, required: true },
    probes: { type: Array, default: () => [] }, options: { type: Array, default: () => [] }, placeholder: String },
  emits: ["edit"],
  data() { return { inserting: null, message: "" }; },
  methods: {
    cellName(probe) { return `${this.title} probe ${probe}`; },
    tooltip(probe) { return this.kind === "current" ? `I(${probe})` : null; },
    // Runs `op` on a copy; emits only real changes, so a no-op leaves the study untouched.
    apply(op, text) {
      const next = [...this.probes];
      const outcome = op(next);
      this.message = "";
      if (outcome === "duplicate") this.message = duplicateProbeMessage(text, this.kind);
      else if (outcome === "changed" || outcome === "removed") this.$emit("edit", (list) => list.splice(0, list.length, ...next));
      return outcome;
    },
    // Enter or a pick leaves focus in the cell: move it to the blank row, like a sheet's Enter.
    stillFocused() { const el = document.activeElement; return !!el && this.$el.contains(el) && el.tagName === "INPUT"; },
    focusBlank() { this.$nextTick(() => { const input = this.$el.querySelector(".probe-blank input"); if (input) input.focus(); }); },
    // `probe` is the name the row was rendered with: a row being removed can still blur (and commit)
    // as it leaves the page, and that stale commit must not land on whatever now sits at `index`.
    editRow(index, probe, text) {
      if (this.probes[index] !== probe) return;
      const keep = this.stillFocused();
      const outcome = this.apply((list) => renameProbe(list, index, text), text);
      if (keep && (outcome === "changed" || outcome === "removed")) this.focusBlank();
    },
    remove(index) { this.message = ""; this.apply((list) => { list.splice(index, 1); return "removed"; }); },
    append(text) { this.apply((list) => insertProbe(list, list.length, text), text); },
    openInsert(index) {
      this.message = "";
      this.inserting = index;
      this.$nextTick(() => { const input = this.$el.querySelector(".probe-insert input"); if (input) input.focus(); });
    },
    // Enter with a duplicate keeps the row open for another try; leaving or a blank closes it.
    commitInsert(text) {
      const index = this.inserting;
      if (index === null) return;
      const focused = this.stillFocused();
      const outcome = this.apply((list) => insertProbe(list, index, text), text);
      if (outcome !== "duplicate" || !focused) this.inserting = null;
      if (focused && outcome === "changed") this.focusBlank();
    },
    insertName(probe) { return `Insert ${this.kind} probe above ${probe}`; },
  },
  template: `<div class="probe-table" role="group" :aria-label="title + ' probes'" @input="message = ''">
      <div class="probe-head">{{ title }}</div>
      <template v-for="(probe, i) in probes" :key="i + ':' + probe">
        <div v-if="inserting === i" class="probe-row probe-insert" @keydown.esc="inserting = null">
          <Combo model-value="" :options="options" :placeholder="placeholder" :label="'New ' + kind + ' probe above ' + probe"
                 commit-on-blur commit-empty revert-on-escape @commit="commitInsert" />
        </div>
        <div class="probe-row" :title="tooltip(probe)">
          <span class="insert-zone"><button type="button" class="insert-bubble" tabindex="-1" :title="insertName(probe)"
                :aria-label="insertName(probe)" @click="openInsert(i)"><Icon name="add_circle"/></button></span>
          <Combo :model-value="probe" :options="options" :label="cellName(probe)"
                 commit-on-blur commit-empty revert-on-escape @commit="editRow(i, probe, $event)" />
          <button type="button" class="probe-remove" :title="'Remove ' + kind + ' probe ' + probe"
                  :aria-label="'Remove ' + kind + ' probe ' + probe" @click="remove(i)"><Icon name="close"/></button>
        </div>
      </template>
      <div class="probe-row probe-blank">
        <Combo model-value="" :options="options" :placeholder="placeholder" :label="'Add ' + kind + ' probe'"
               commit-on-blur revert-on-escape @commit="append" />
      </div>
      <div v-if="message" class="probe-message" role="status">{{ message }}</div>
    </div>`,
};

// The clash choice for one copy: `prompt` is { section, clashes, modes, apply }. Choosing a mode
// closes it and applies the copy; Cancel closes it and changes nothing.
const MODE_TEXT = { skip: "Skip", overwrite: "Overwrite", both: "Keep both" };
export const CopyPrompt = {
  props: { prompt: { type: Object, required: true } },
  emits: ["close"],
  methods: {
    modeText: (mode) => MODE_TEXT[mode],
    choose(mode) {
      const { apply } = this.prompt;
      this.$emit("close");
      apply(mode);
    },
  },
  template: `<div class="banner error copy-prompt" role="group" aria-label="Copy clashes">
      <span>{{ prompt.clashes.join(', ') }} already exist{{ prompt.clashes.length === 1 ? 's' : '' }} here.</span>
      <button v-for="mode in prompt.modes" :key="mode" @click="choose(mode)">{{ modeText(mode) }}</button>
      <button @click="$emit('close')">Cancel</button>
    </div>`,
};

// Editing behaviour for the selected study. `config`, `study`, `netlist` and `copyPrompt` are
// refs owned by the App.
export function useStudyEditors({ config, study, netlist, copyPrompt, functions }) {
  const nets = computed(() => (netlist.value && netlist.value.available ? netlist.value.nets : []));
  const components = computed(() => (netlist.value && netlist.value.available ? netlist.value.components : []));
  // Top-level models of the netlist: name as written -> parameter names on its card.
  const models = computed(() => (netlist.value && netlist.value.available ? netlist.value.models || {} : {}));
  const currentEntries = computed(() => (netlist.value && netlist.value.available ? netlist.value.currents || [] : []));

  const sameName = (a, b) => a.toLowerCase() === b.toLowerCase(); // SPICE names are case-insensitive
  // Suggestions exclude what is already used: a probe once, a component ref once.
  const unused = (kind, options) => options.filter((o) => !probesOf(study.value, kind).some((p) => sameName(p, o)));
  const probeOptions = computed(() => (study.value ? unused("voltage", nets.value) : []));
  // Current probes: the netlist's entries and the study's harness sources, as rendered (V<name>).
  const currentOptions = computed(() => {
    if (!study.value) return [];
    const harness = (study.value.sources || []).filter((s) => s.name).map((s) => `V${s.name}`);
    return unused("current", [...currentEntries.value, ...harness.filter((h) => !currentEntries.value.some((c) => sameName(c, h)))]);
  });
  function refOptions(index) {
    const used = (study.value.parameters || []).filter((p, i) => i !== index && isComponentEntry(p)).map((p) => p.ref || "");
    return components.value.filter((c) => !used.some((u) => sameName(u, c)));
  }

  const isModelEntry = (p) => "model" in p;
  const isParamEntry = (p) => "param" in p;
  const isComponentEntry = (p) => !isModelEntry(p) && !isParamEntry(p);
  // Netlist top-level `.param` names not chosen by the study's other `.param` entries.
  function paramDefOptions(index) {
    const used = (study.value.parameters || []).filter((p, i) => i !== index && isParamEntry(p)).map((p) => p.param || "");
    return Object.keys(paramDefs()).filter((n) => !used.some((u) => sameName(u, n)));
  }
  // The netlist's `.param` definitions (name -> value text), empty while the netlist is unavailable.
  const paramDefs = () => (netlist.value && netlist.value.available && netlist.value.param_defs) || {};
  // The netlist's value text for a `.param` name (case-insensitive), or null if it defines none.
  function paramDefValue(name) {
    const defs = paramDefs();
    const key = Object.keys(defs).find((k) => sameName(k, (name || "").trim()));
    return key === undefined ? null : defs[key];
  }
  // On commit of a `.param` name: fill an empty value from the netlist; never overwrite a value.
  function fillParamValue(parameter, text, was) {
    if (was !== undefined && sameName(was.trim(), text.trim())) return;
    if ((parameter.value ?? "") !== "") return;
    const value = paramDefValue(text);
    if (value !== null) parameter.value = value;
  }
  // Model names not chosen by the study's other model entries.
  function modelOptions(index) {
    const used = (study.value.parameters || []).filter((p, i) => i !== index && isModelEntry(p)).map((p) => p.model || "");
    return Object.keys(models.value).filter((m) => !used.some((u) => sameName(u, m)));
  }
  // The entry's model's known parameter names, minus those already on the entry (other than `name`).
  function paramNameOptions(parameter, name) {
    const key = Object.keys(models.value).find((m) => sameName(m, parameter.model || ""));
    if (key === undefined) return [];
    const others = Object.keys(parameter.params || {}).filter((k) => k !== name);
    return models.value[key].filter((n) => !others.some((o) => sameName(o, n)));
  }

  // --- autopopulating params from the netlist ---
  // The netlist's settings for the entry's ref or model (case-insensitive), or null if there are none.
  function partValues(parameter, text) {
    if (!netlist.value || !netlist.value.available || !netlist.value.params) return null;
    const table = isModelEntry(parameter) ? netlist.value.params.models : netlist.value.params.components;
    const name = text ?? (isModelEntry(parameter) ? parameter.model : parameter.ref) ?? "";
    const key = Object.keys(table || {}).find((k) => sameName(k, name.trim()));
    return key !== undefined && Object.keys(table[key]).length ? table[key] : null;
  }
  // On commit of a ref/model: add the part's missing params. Dirty follows from the config changing.
  // Does nothing when the text is the value the input held on focus (case-insensitive, trimmed).
  function autopopulateEntry(parameter, text, was) {
    if (was !== undefined && sameName(was.trim(), text.trim())) return;
    const values = partValues(parameter, text);
    if (values) autopopulate(parameter, values);
  }
  const canReset = (parameter) => (isParamEntry(parameter) ? paramDefValue(parameter.param) !== null : partValues(parameter) !== null);
  const resetIsNoop = (parameter) => {
    if (isParamEntry(parameter)) return paramDefValue(parameter.param) === null || parameter.value === paramDefValue(parameter.param);
    const v = partValues(parameter);
    return !v || sameParams(parameter.params, v);
  };

  // Reset-only undo history: {parameter (the entry), before (copy of its params or undefined)}.
  const resetHistory = [];
  function resetEntry(parameter) {
    if (isParamEntry(parameter)) {
      const value = paramDefValue(parameter.param);
      if (value === null || parameter.value === value) return;
      resetHistory.push({ parameter: toRaw(parameter), before: parameter.value });
      parameter.value = value;
      return;
    }
    const values = partValues(parameter);
    if (!values || sameParams(parameter.params, values)) return;
    resetHistory.push({ parameter: toRaw(parameter), before: parameter.params ? { ...parameter.params } : undefined });
    parameter.params = resetParams(values);
  }
  const clearResetHistory = () => { resetHistory.length = 0; };
  function undoReset() {
    while (resetHistory.length) {
      const step = resetHistory.pop();
      // Entries are compared unwrapped (toRaw) because the config holds reactive proxies.
      const entries = ((config.value && config.value.studies) || []).flatMap((st) => st.parameters || []);
      const entry = entries.find((p) => toRaw(p) === step.parameter);
      if (!entry) continue; // its entry was removed
      if (isParamEntry(entry)) entry.value = step.before;
      else if (step.before === undefined) delete entry.params; else entry.params = step.before;
      return true;
    }
    return false;
  }
  document.addEventListener("keydown", (event) => {
    if (event.key.toLowerCase() !== "z" || !(event.ctrlKey || event.metaKey) || event.shiftKey || event.altKey) return;
    const t = event.target;
    if (t && t.closest && (t.closest("input, textarea") || t.isContentEditable)) return;
    if (undoReset()) event.preventDefault();
  });

  // A probe table's edit: `fn` rewrites the kind's list (created, or upgraded from the list form, only now).
  function editProbes(kind, fn) { fn(editableProbes(study.value, kind)); }
  function addParameter() {
    if (!study.value.parameters) study.value.parameters = [];
    study.value.parameters.push({ ref: "" });
  }
  function addParamEntry() {
    if (!study.value.parameters) study.value.parameters = [];
    study.value.parameters.push({ param: "", value: "" });
  }
  function addModelParameter() {
    if (!study.value.parameters) study.value.parameters = [];
    study.value.parameters.push({ model: "" });
  }
  function setValue(parameter, text) {
    if (text === "") delete parameter.value; else parameter.value = text;
  }
  // dc/ac keys are matched in any case; an existing spelling is edited in place, new keys are lowercase.
  const sourceKeys = (parameter, name) => Object.keys(parameter).filter((k) => k.toLowerCase() === name);
  const isSource = (ref) => /^[vi]/i.test(ref || "");
  const showSource = (p) => isSource(p.ref) || sourceKeys(p, "dc").length > 0 || sourceKeys(p, "ac").length > 0;
  // V/I rows use DC/AC instead of a value; a value already stored is still shown (as a warning) so it can be removed.
  const showValue = (p) => !isSource(p.ref) || (p.value ?? "") !== "";
  function sourceValue(parameter, name) {
    const keys = sourceKeys(parameter, name);
    return keys.length ? parameter[keys[keys.length - 1]] : "";
  }
  function setSource(parameter, name, text) {
    const keys = sourceKeys(parameter, name);
    if (text === "") { keys.forEach((k) => delete parameter[k]); return; }
    parameter[keys.length ? keys[keys.length - 1] : name] = text;
  }
  // --- AC values: a magnitude alone, or {mag, phase} (parts and harness sources alike) ---
  // A stored AC is a bare value (string or number) or an object; one the UI can't show is read-only.
  const acKnown = (value) => value === undefined || typeof value !== "object" || value === null
    || ("mag" in value && Object.keys(value).every((k) => k === "mag" || k === "phase"));
  function acPart(value, field) {
    if (value === undefined || value === null) return "";
    if (typeof value !== "object") return field === "mag" ? String(value) : "";
    return field in value ? String(value[field]) : "";
  }
  // Edit one field of an AC value. Clearing the magnitude removes the AC (phase too); a phase
  // needs a magnitude; with no phase the AC is saved as the magnitude alone. Untouched parts keep
  // their JSON type.
  function editAc(target, keys, newKey, field, text) {
    const key = keys.length ? keys[keys.length - 1] : newKey;
    const value = keys.length ? target[key] : undefined;
    let mag = value !== null && typeof value === "object" ? value.mag : value;
    let phase = value !== null && typeof value === "object" ? value.phase : undefined;
    if (field === "mag") {
      if (text === "") { keys.forEach((k) => delete target[k]); return; }
      mag = text;
    } else {
      if (mag === undefined || mag === "") return;
      phase = text === "" ? undefined : text;
    }
    target[key] = phase === undefined ? mag : { mag, phase };
  }
  const partAcValue = (parameter) => { const keys = sourceKeys(parameter, "ac"); return keys.length ? parameter[keys[keys.length - 1]] : undefined; };
  const partAc = (parameter, field) => acPart(partAcValue(parameter), field);
  const setPartAc = (parameter, field, text) => editAc(parameter, sourceKeys(parameter, "ac"), "ac", field, text);
  const sourceAcKeys = (source) => Object.keys(source).filter((k) => k.toLowerCase() === "ac");
  const sourceAcValue = (source) => { const keys = sourceAcKeys(source); return keys.length ? source[keys[keys.length - 1]] : undefined; };
  const sourceAc = (source, field) => acPart(sourceAcValue(source), field);
  const setSourceAc = (source, field, text) => editAc(source, sourceAcKeys(source), "AC", field, text);
  const sourceAcKnown = (source) => acKnown(sourceAcValue(source));
  const partAcKnown = (parameter) => acKnown(partAcValue(parameter));
  // "AC 1 90"-style text for read-only views.
  const acText = (value) => (value === undefined ? "" : acPart(value, "mag") + (acPart(value, "phase") ? ` ${acPart(value, "phase")}°` : ""));

  function addParam(parameter) {
    if (!parameter.params) parameter.params = {};
    parameter.params[""] = "";
  }
  function renameParam(parameter, from, to) {
    to = to.trim();
    if (to === from || (to in parameter.params)) return;
    const rebuilt = {};
    for (const [k, v] of Object.entries(parameter.params)) rebuilt[k === from ? to : k] = v;
    parameter.params = rebuilt;
  }
  function removeParam(parameter, name) {
    delete parameter.params[name];
    if (!Object.keys(parameter.params).length) delete parameter.params;
  }

  // --- transient analysis (tran studies) ---
  // Same rule as source DC: an untouched value keeps its JSON type, an edit stores the text as
  // typed, empty removes the key (so a cleared tstep/tstop is caught by save validation).
  function analysisValue(target, key) {
    const analysis = target.analysis || {};
    return key in analysis ? String(analysis[key]) : "";
  }
  function setAnalysis(target, key, text) {
    if (!target.analysis) target.analysis = {};
    if (text === "") delete target.analysis[key]; else target.analysis[key] = text;
  }
  // AC sweep points: a whole number is saved as a JSON integer, other text as typed (so validation
  // reports it), empty removes the key.
  function setPoints(target, text) {
    if (!target.analysis) target.analysis = {};
    const trimmed = text.trim();
    if (trimmed === "") delete target.analysis.points;
    else target.analysis.points = /^\d+$/.test(trimmed) ? Number(trimmed) : text;
  }
  const POINTS_LABEL = { dec: "points/dec", oct: "points/oct", lin: "points" };
  const pointsLabel = (target) => POINTS_LABEL[(target.analysis || {}).variation] || "points";
  // Checked saves true; unchecked saves false only if the key was already there.
  function setUic(target, checked) {
    if (!target.analysis) target.analysis = {};
    if (checked) target.analysis.uic = true;
    else if ("uic" in target.analysis) target.analysis.uic = false;
  }

  // --- harness sources ---
  const GROUND = new Set(["0", "gnd"]);
  const dcKeys = (source) => Object.keys(source).filter((k) => k.toLowerCase() === "dc");
  function dcValue(source) {
    const keys = dcKeys(source);
    return keys.length ? String(source[keys[keys.length - 1]]) : "";
  }
  // An untouched DC keeps its loaded JSON type; an edit stores the text as typed, empty removes the key.
  function setDc(source, text) {
    const keys = dcKeys(source);
    if (text === "") { keys.forEach((k) => delete source[k]); return; }
    source[keys.length ? keys[keys.length - 1] : "DC"] = text;
  }
  // Suggestions for a source net: ground plus the netlist's nets.
  const sourceNets = computed(() => ["GND", ...nets.value.filter((n) => !GROUND.has(n.toLowerCase()))]);
  const unknownNet = (net) => !!net && netlist.value && netlist.value.available
    && !GROUND.has(net.toLowerCase()) && !nets.value.some((n) => sameName(n, net));
  const nameClash = (source) => (source.name && netlist.value && netlist.value.available
    ? components.value.find((c) => sameName(c, "V" + source.name)) : undefined);
  function addSource() {
    if (!study.value.sources) study.value.sources = [];
    study.value.sources.push({ name: "", type: "V", nets: ["", "GND"] });
  }
  function removeSource(index) {
    study.value.sources.splice(index, 1);
    if (!study.value.sources.length) delete study.value.sources;
  }
  // --- copying from other studies (merge rules above; one clash prompt open at a time) ---
  const studyLabel = (s) => s.name || "Untitled";
  const copyCandidates = (count) => (config.value && study.value
    ? config.value.studies.filter((s) => s !== study.value).map((s) => ({ id: s.id, name: studyLabel(s), count: count(s) })).filter((c) => c.count > 0)
    : []);
  const probeCopyCandidates = computed(() => copyCandidates((s) => probesOf(s, "voltage").length + probesOf(s, "current").length));
  const parameterCopyCandidates = computed(() => copyCandidates((s) => copyableParameters(s).length));
  const sourceCopyCandidates = computed(() => copyCandidates((s) => (Array.isArray(s.sources) ? s.sources.length : 0)));
  const studyById = (id) => config.value.studies.find((s) => s.id === id);
  const deepCopy = (value) => JSON.parse(JSON.stringify(value));
  // Starts a copy into the selected study: drops any open prompt, then merges at once or asks.
  function startCopy(section, incoming, clashes, modes, merge) {
    copyPrompt.value = null;
    if (!incoming.length) return;
    if (clashes.length) copyPrompt.value = { section, clashes, modes, apply: merge };
    else merge("skip");
  }
  function copyProbes(id) {
    copyPrompt.value = null;
    const from = studyById(id);
    if (from) mergeProbes(study.value, from);
  }
  function copyParameters(id) {
    const from = studyById(id);
    const target = study.value;
    const incoming = from ? deepCopy(copyableParameters(from)) : [];
    startCopy("parameters", incoming, parameterClashes(target.parameters || [], incoming), ["skip", "overwrite"], (mode) => {
      if (!target.parameters) target.parameters = [];
      mergeParameters(target.parameters, incoming, mode);
    });
  }
  function copySources(id) {
    const from = studyById(id);
    const target = study.value;
    const incoming = from && Array.isArray(from.sources) ? deepCopy(from.sources) : [];
    startCopy("sources", incoming, sourceClashes(target.sources || [], incoming), ["skip", "overwrite", "both"], (mode) => {
      if (!target.sources) target.sources = [];
      mergeSources(target.sources, incoming, mode);
      if (!target.sources.length) delete target.sources;
    });
  }

  // --- source stimuli (the function table comes from /api/stimulus/functions) ---
  const fnOf = (type) => (functions.value || []).find((f) => f.name === type);
  const stimulusKnown = (source) => !source.stimulus || !!fnOf(source.stimulus.type);
  const stimulusType = (source) => (source.stimulus ? source.stimulus.type : "");
  const summaryOf = (source, keep) => stimulusSummary(fnOf(stimulusType(source)), source.stimulus, keep);
  // Stimuli set aside by a function switch, restored when the source switches back (never saved).
  const setAside = new WeakMap();
  function setFunction(source, type) {
    const stash = setAside.get(source) || {};
    setAside.set(source, stash);
    if (source.stimulus) stash[source.stimulus.type] = source.stimulus;
    if (!type) { delete source.stimulus; return; }
    const fn = fnOf(type);
    source.stimulus = stash[type] || (fn && fn.points ? { type, points: [[0, 0]] } : { type, params: {} });
  }
  // Same rule as DC: an untouched value keeps its JSON type, an edit stores the text, empty removes it.
  function stimulusValue(source, name) {
    const params = (source.stimulus && source.stimulus.params) || {};
    return name in params ? String(params[name]) : "";
  }
  function setStimulusParam(source, name, text) {
    const stimulus = source.stimulus;
    if (text === "") {
      if (stimulus.params) { delete stimulus.params[name]; if (!Object.keys(stimulus.params).length) delete stimulus.params; }
      return;
    }
    if (!stimulus.params) stimulus.params = {};
    stimulus.params[name] = text;
  }
  const positionalParams = (source) => (fnOf(stimulusType(source))?.params || []).filter((p) => !p.named);
  const namedParams = (source) => (fnOf(stimulusType(source))?.params || []).filter((p) => p.named);
  // Empty parameters that have no gap fill but sit before a set one: name -> the later parameter.
  function gapWarnings(source) {
    const params = (source.stimulus && source.stimulus.params) || {};
    const positional = positionalParams(source);
    const warnings = {};
    positional.forEach((p, i) => {
      if (p.name in params || p.fillable || p.required) return;
      const later = positional.slice(i + 1).find((q) => q.name in params);
      if (later) warnings[p.name] = later.name;
    });
    return warnings;
  }
  const pointText = (point, j) => (point[j] === undefined ? "" : String(point[j]));
  function setPoint(source, i, j, text) { source.stimulus.points[i][j] = text; }
  function addPoint(source) { source.stimulus.points.push(["", ""]); }
  function removePoint(source, i) { source.stimulus.points.splice(i, 1); }
  // PWL file import: read in the browser, never sent to the server, no reference kept.
  const importNotice = ref(null); // { source, text }
  async function importPoints(source, event) {
    const file = event.target.files && event.target.files[0];
    event.target.value = "";
    if (!file) return;
    const parsed = parsePwlText(await file.text());
    if (parsed.error) { importNotice.value = { source, text: `${file.name}: ${parsed.error}` }; return; }
    if (source.stimulus.points.length > 1 && !confirm(`Replace the ${source.stimulus.points.length} points with ${parsed.points.length} from ${file.name}?`)) return;
    source.stimulus.points = parsed.points;
    importNotice.value = null;
  }
  const noticeFor = (source) => (importNotice.value && importNotice.value.source === source ? importNotice.value.text : "");

  return {
    fnOf, stimulusKnown, stimulusType, summaryOf, setFunction, stimulusValue, setStimulusParam, positionalParams, namedParams,
    gapWarnings, pointText, setPoint, addPoint, removePoint, importPoints, noticeFor,
    probeOptions, currentOptions, refOptions, models, isModelEntry, isParamEntry, addParamEntry, paramDefOptions, fillParamValue, addModelParameter, modelOptions, paramNameOptions, editProbes, addParameter, setValue, isSource, showSource, showValue, sourceValue, setSource,
    autopopulateEntry, resetEntry, canReset, resetIsNoop, clearResetHistory,
    partAc, setPartAc, partAcKnown, sourceAc, setSourceAc, sourceAcKnown, sourceAcValue, acText, setPoints, pointsLabel,
    addParam, renameParam, removeParam, analysisValue, setAnalysis, setUic, dcValue, setDc, sourceNets, unknownNet, nameClash, addSource, removeSource,
    probeCopyCandidates, parameterCopyCandidates, sourceCopyCandidates, copyProbes, copyParameters, copySources,
  };
}

// Editing the config's project-wide `simulator` object (compatibility mode and solver options).
// Empty parts are removed so an unset config saves without a `simulator` key; an untouched value
// keeps its loaded JSON type, as for source DC. `choices` is GET /api/simulator's compatibility.
export function useSimulatorEditor({ config, choices }) {
  const simulator = () => (config.value && config.value.simulator) || {};
  function tidy() {
    const sim = config.value.simulator;
    if (!sim) return;
    if (sim.options && !Object.keys(sim.options).length) delete sim.options;
    if (!Object.keys(sim).length) delete config.value.simulator;
  }
  function ensure() {
    if (!config.value.simulator) config.value.simulator = {};
    return config.value.simulator;
  }
  // The stored mode as picker state; a value outside the accepted list shows as "custom".
  function compat() {
    const mode = simulator().compatibility;
    if (mode === undefined) return { dialect: "", whole: false };
    const whole = choices.value.whole || "a";
    const flags = (choices.value.dialects || []).map((d) => d.flag);
    if (mode === whole) return { dialect: "", whole: true };
    if (flags.includes(mode)) return { dialect: mode, whole: false };
    if (typeof mode === "string" && mode.endsWith(whole) && flags.includes(mode.slice(0, -whole.length))) {
      return { dialect: mode.slice(0, -whole.length), whole: true };
    }
    return { dialect: "custom", whole: false };
  }
  function setCompatibility(dialect, whole) {
    if (dialect === "custom") return; // keep a hand-edited value until another choice is made
    const mode = dialect + (whole ? choices.value.whole || "a" : "");
    if (mode) ensure().compatibility = mode;
    else if (config.value.simulator) { delete config.value.simulator.compatibility; tidy(); }
  }
  const options = () => simulator().options || {};
  // true (an option without a value) shows as a blank field.
  const optionText = (value) => (value === true ? "" : String(value));
  function setOption(name, text) { ensure().options[name] = text === "" ? true : text; }
  function addOption() {
    const sim = ensure();
    if (!sim.options) sim.options = {};
    sim.options[""] = true;
  }
  function renameOption(from, to) {
    to = to.trim();
    const current = options();
    if (to === from || to in current) return;
    const rebuilt = {};
    for (const [k, v] of Object.entries(current)) rebuilt[k === from ? to : k] = v;
    ensure().options = rebuilt;
  }
  function removeOption(name) {
    delete config.value.simulator.options[name];
    tidy();
  }
  function simulatorSummary() {
    const sim = simulator();
    const count = Object.keys(sim.options || {}).filter((name) => name !== "").length; // not a row still being named
    const parts = [];
    if (sim.compatibility !== undefined) parts.push(String(sim.compatibility));
    if (count) parts.push(`${count} option${count === 1 ? "" : "s"}`);
    return parts.length ? parts.join(" · ") : "defaults";
  }
  return { compat, setCompatibility, options, optionText, setOption, addOption, renameOption, removeOption, simulatorSummary };
}
