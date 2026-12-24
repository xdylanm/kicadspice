// Study editors: the suggestion combo box and the editing logic for probes, parameters and
// test-harness sources. The markup lives in the App template; this module holds the behaviour.
import { computed, ref, toRaw } from "./vendor/vue.esm-browser.prod.js";
import { Icon } from "./icons.js";
import { stimulusSummary, parsePwlText } from "./stimulus.js";
import { PROBE_KINDS, editableProbes, probesOf } from "./probes.js";
import * as sw from "./sweep.js";
import { exprContext, matchNames, insertName } from "./expr.js";

// The suggestion list's behaviour shared by Combo and ExprInput: the highlighted item (`active`, reached by
// "key" or "mouse"), its scrolling, the list's fit inside the panel that would clip it (`maxWidth`, `maxHeight`,
// `up`: open above the input) and the tip showing the full text of an elided item. The component defines `shown`.
const listBehaviour = {
  data() { return { active: -1, activeBy: "key", maxWidth: null, maxHeight: null, up: false, tip: null }; },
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
      let left = list.getBoundingClientRect().left;
      // A list with a minimum width wider than a narrow field (ExprInput) shifts left to stay inside the box, never past its left edge.
      if (this.shiftable) {
        left -= this.shiftX;
        this.shiftX = -Math.max(Math.min(left + list.getBoundingClientRect().width - (box.right - 4), left - box.left), 0);
        left += this.shiftX;
      }
      this.maxWidth = Math.max(box.right - left - 4, this.$el.offsetWidth);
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
  },
};

// Text input with a suggestion list anchored directly beneath it. Any text is accepted; the
// list only offers `options` that match what was typed. Emits `commit` with the chosen or typed
// text (Enter, picking an item, and blur when `commitOnBlur`) and, as a second argument, the
// value the input held when it gained focus (or since the last commit), "" if it never had focus.
export const Combo = {
  props: { modelValue: { type: String, default: "" }, options: { type: Array, default: () => [] }, placeholder: String, label: String, commitOnBlur: Boolean,
    // Table cells: a blank commit is meaningful (it removes), and Escape shows the stored value again.
    commitEmpty: Boolean, revertOnEscape: Boolean,
    // option -> a muted note shown after it in the list (e.g. its kind); filtering and commits use the option alone.
    notes: { type: Object, default: null } },
  emits: ["update:modelValue", "commit"],
  data() { return { open: false, typed: false, draft: null, focusValue: "" }; },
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
  mixins: [listBehaviour],
  methods: {
    onInput(event) { this.hideTip(); this.typed = true; this.active = -1; this.open = true; this.draft = event.target.value; this.$emit("update:modelValue", event.target.value); },
    onFocus() { this.typed = false; this.open = true; this.focusValue = this.modelValue; },
    commit(text) {
      const was = this.focusValue;
      this.focusValue = text;
      this.$emit("commit", text, was);
      // A pick or Enter commits with focus still in the field, which raises no change event: say it is done,
      // so the undo history ends the edit here (see app.js).
      this.$nextTick(() => { const input = this.$el && this.$el.querySelector && this.$el.querySelector("input"); if (input) input.dispatchEvent(new Event("change", { bubbles: true })); });
    },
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
            @mousedown.prevent="pick(option)" @mousemove="hover(i)">{{ option }}<span v-if="notes && notes[option]" class="note">{{ notes[option] }}</span></li>
      </ul>
      <!-- In body so no panel clips it; it lies over its item and lets clicks through to it. -->
      <Teleport to="body">
        <div v-if="tip" class="combo-tip" aria-hidden="true"
             :style="{ left: tip.left + 'px', top: tip.top + 'px', minWidth: tip.minWidth + 'px', maxWidth: 'calc(100vw - ' + (tip.left + 8) + 'px)' }">{{ tip.text }}</div>
      </Teleport>
    </span>`,
};

// A plain text input that offers the study's `.param` names while a name is typed inside braces
// ({n}, {2*m}). Every attribute and listener (value, @input, @change, class, ...) goes to the inner
// input, so it replaces a bare <input> unchanged; a picked name is written like typed text, with
// an `input` event. `names` ({ name, value } items) overrides the injected `exprNames(exclude)`.
export const ExprInput = {
  inheritAttrs: false,
  props: { names: { type: Array, default: null }, exclude: { type: String, default: "" } },
  inject: { exprNames: { default: null } },
  data() { return { open: false, ctx: null, focusText: "", seenChange: false, shiftable: true, shiftX: 0 }; },
  computed: {
    inScope() { return this.names || (this.exprNames ? this.exprNames(this.exclude) : []); },
    items() { return this.ctx ? matchNames(this.inScope, this.ctx.prefix) : []; },
    shown() { return this.open && this.items.length > 0; },
  },
  mixins: [listBehaviour],
  methods: {
    close() { this.open = false; this.ctx = null; this.active = -1; },
    onInput() {
      if (this.picking) return;
      this.hideTip();
      const el = this.$refs.input;
      this.ctx = el.selectionStart === el.selectionEnd ? exprContext(el.value, el.selectionStart) : null;
      this.active = -1;
      this.open = !!this.ctx;
    },
    onFocus() { this.focusText = this.$refs.input.value; this.seenChange = false; },
    onBlur() {
      this.close();
      const el = this.$refs.input;
      // A programmatic pick may not raise `change` on blur (the sweep editor commits on it).
      if (!this.seenChange && el.value !== this.focusText) el.dispatchEvent(new Event("change", { bubbles: true }));
    },
    onKeyup(event) { if (["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) this.close(); },
    pick(i) {
      const item = this.items[i], el = this.$refs.input;
      if (!item || !el) return;
      const { text, caret } = insertName(el.value, this.ctx, item.name);
      this.picking = true;
      try {
        el.value = text;
        el.setSelectionRange(caret, caret);
        el.dispatchEvent(new Event("input", { bubbles: true }));
      } finally { this.picking = false; }
      this.hideTip();
      this.close();
    },
    onKey(event) {
      if (!this.shown) return;
      const count = this.items.length;
      if (event.key === "ArrowDown" || event.key === "ArrowUp") {
        event.preventDefault();
        this.activeBy = "key";
        this.active = (this.active + (event.key === "ArrowDown" ? 1 : -1) + count) % count;
      } else if (event.key === "Enter" || event.key === "Tab") {
        if (this.active >= 0) { event.preventDefault(); this.pick(this.active); }
        else this.close();
      } else if (event.key === "Escape") {
        event.preventDefault();
        event.stopPropagation();
        this.close();
      }
    },
  },
  template: `
    <span class="combo expr">
      <input ref="input" v-bind="$attrs" autocomplete="off" role="combobox" aria-autocomplete="list" :aria-expanded="shown"
             @input="onInput" @focus="onFocus" @blur="onBlur" @keydown="onKey" @keyup="onKeyup" @click="close" @change="seenChange = true">
      <ul v-if="shown" ref="list" class="combo-list" role="listbox" tabindex="-1" @mousedown.prevent
          :style="maxWidth ? { maxWidth: maxWidth + 'px', maxHeight: maxHeight + 'px', left: shiftX + 'px' } : null" @scroll="hideTip" @mouseleave="hideTip">
        <li v-for="(item, i) in items" :key="item.name" role="option" :class="{ active: i === active }"
            @mousedown.prevent="pick(i)" @mousemove="hover(i)">{{ item.name }}<span v-if="item.value" class="note">{{ item.value }}</span></li>
      </ul>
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
// The swept grid lines of a study whose value is empty, as "<target> <setting>" labels. A swept
// setting needs a nominal value: the blank-row cleanup would otherwise drop the line.
export function sweptBlank(study) {
  if (!study || !Array.isArray(study.sweep) || !Array.isArray(study.parameters)) return [];
  const out = [];
  const seen = new Set();
  for (const entry of study.parameters) {
    if (!plainObject(entry)) continue;
    const kind = kindLetter(entry), name = String(targetOf(entry)).trim();
    for (const line of entrySettings(entry)) {
      const key = sw.lineKey(kind, name, line);
      if (seen.has(key)) continue;
      seen.add(key);
      if (!sw.findTarget(study.sweep, key)) continue;
      const v = settingText(entry, line);
      const text = v !== null && typeof v === "object" ? acPart(v, "mag") : v;
      if (isBlank(text)) out.push(kind === "P" ? name : `${name} ${line.label || line.name}`);
    }
  }
  return out;
}
// An entry's lines before an edit, as { name, key }; `name` stands in for its target text.
export function sweepSnapshot(entry, name) {
  if (!plainObject(entry)) return [];
  const kind = kindLetter(entry), target = String(name ?? targetOf(entry)).trim();
  return entrySettings(entry).map((l) => ({ name: l.name.toLowerCase(), key: sw.lineKey(kind, target, l) }));
}
// After an edit to `entry` (null: it was removed), keeps the study's sweep pointing at its lines: a
// line found again by name (`renamed` maps an old lowercase name to its new one) has its target
// retargeted; a line that is gone takes its target off its axis, unless another line still sets that key.
export function syncSweepLines(study, entry, before, renamed = {}) {
  if (!Array.isArray(study.sweep)) return;
  const now = entry && plainObject(entry) ? entrySettings(entry) : [];
  const keysNow = () => (study.parameters || []).filter(plainObject).flatMap((e) => sweepSnapshot(e).map((l) => l.key));
  for (const old of before) {
    if (!Array.isArray(study.sweep)) return;
    const name = renamed[old.name] ?? old.name;
    const line = now.find((l) => l.name.toLowerCase() === name);
    if (line) {
      const target = sw.targetForLine(kindLetter(entry), String(targetOf(entry)).trim(), line);
      if (sw.targetKey(target) !== old.key) sw.retarget(study, old.key, target);
    } else if (!keysNow().includes(old.key)) sw.untarget(study, old.key);
  }
}

// The save error for a config with swept settings that have no value, or "".
export function sweptBlankError(config) {
  for (const study of (config && config.studies) || []) {
    const blank = sweptBlank(study);
    if (blank.length) return `Study ${study.name || study.id}: ${blank.join(", ")} ${blank.length > 1 ? "are" : "is"} swept, and a swept setting needs a nominal value.`;
  }
  return "";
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
      // The grid keeps a cleared value/dc/ac as "" so its line stays while editing; it is not saved.
      if (entryKind(entry) === "ref") for (const k of Object.keys(entry)) if (SLOTS.includes(k.toLowerCase()) && isBlank(entry[k])) delete entry[k];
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

// --- AC values: a magnitude alone, or {mag, phase} (parts and harness sources alike) ---
// A stored AC is a bare value (string or number) or an object; one the UI can't show is read-only.
export const acKnown = (value) => value === undefined || typeof value !== "object" || value === null
  || ("mag" in value && Object.keys(value).every((k) => k === "mag" || k === "phase"));
export function acPart(value, field) {
  if (value === undefined || value === null) return "";
  if (typeof value !== "object") return field === "mag" ? String(value) : "";
  return field in value ? String(value[field]) : "";
}

// --- the parameter grid: one line per setting ---
// A part entry's own keys, matched in any case (an existing spelling is kept; new keys are lowercase).
const SLOTS = ["value", "dc", "ac"];
// A part's own value is shown as "[value]", so it can't be mistaken for a param named "value".
// Typed back (with or without the brackets) it still means the part's value.
export const VALUE_LABEL = "[value]";
const settingName = (text) => { const t = String(text ?? "").trim(); return t.toLowerCase() === VALUE_LABEL ? "value" : t; };
const KIND_KEY = { E: "ref", M: "model", P: "param" };
// The source table's add row: append a V source named `name` (trimmed), negative net GND, no DC.
// Returns its index, or -1 (and changes nothing) for a blank name.
export function appendSource(study, name) {
  const text = (name ?? "").trim();
  if (!text) return -1;
  if (!study.sources) study.sources = [];
  study.sources.push({ name: text, type: "V", nets: ["", "GND"] });
  return study.sources.length - 1;
}

export const KIND_WORD = { E: "part", M: "model", P: ".param" };
const slotKeys = (entry, slot) => Object.keys(entry).filter((k) => k.toLowerCase() === slot);
const plainObject = (v) => v !== null && typeof v === "object" && !Array.isArray(v);
const paramsOf = (entry) => (plainObject(entry.params) ? entry.params : {});

// "E" (part ref), "M" (model) or "P" (.param).
export const kindLetter = (entry) => ({ ref: "E", model: "M", param: "P" })[entryKind(entry)];
export const targetOf = (entry) => entry[KIND_KEY[kindLetter(entry)]] ?? "";

// The entry's lines in applied order: a part's value, dc and ac (when present), then its params;
// a model's params; a .param's one fixed `value` line. `key` is stable while the setting keeps its name.
export function entrySettings(entry) {
  const kind = kindLetter(entry);
  if (kind === "P") return [{ key: "slot:value", slot: "value", name: "value", fixed: true }];
  const lines = [];
  if (kind === "E") for (const slot of SLOTS) if (slotKeys(entry, slot).length) lines.push({ key: `slot:${slot}`, slot, name: slot, label: slot === "value" ? VALUE_LABEL : slot });
  for (const name of Object.keys(paramsOf(entry))) {
    lines.push({ key: `param:${name}`, slot: "param", name, ambiguous: kind === "E" && SLOTS.includes(name.toLowerCase()) });
  }
  return lines;
}

// A line's stored setting (text, or an AC value that may be an object).
export function settingText(entry, line) {
  if (line.slot === "param") return paramsOf(entry)[line.name];
  if (kindLetter(entry) === "P") return entry.value;
  const keys = slotKeys(entry, line.slot);
  return keys.length ? entry[keys[keys.length - 1]] : undefined;
}

// Whether the entry already has a setting called `name` (case-insensitive), other than `except`.
function hasSetting(entry, name, except) {
  const n = name.toLowerCase();
  return entrySettings(entry).some((l) => l !== except && l.key !== (except && except.key) && l.name.toLowerCase() === n);
}
// Where a setting called `name` goes on this entry: a part's own key, or a param.
const slotFor = (entry, name) => (kindLetter(entry) === "E" && SLOTS.includes(name.toLowerCase()) ? name.toLowerCase() : "param");

// Renames a setting: "same", "changed", "duplicate", or "refused" (a blank name for value/dc/ac,
// or the fixed line of a .param). On a part, a name of value/dc/ac moves the text to that key, and
// renaming one of those moves the text into params, at the end. Params keep their order.
export function renameSetting(entry, line, to) {
  const name = settingName(to);
  if (line.fixed) return "refused";
  if (line.slot !== "param" && !name) return "refused";
  if (line.slot === "param" ? name === line.name : name.toLowerCase() === line.slot) return "same";
  if (hasSetting(entry, name, line)) return "duplicate";
  const text = settingText(entry, line);
  const target = slotFor(entry, name);
  if (line.slot === "param" && target === "param") {
    const rebuilt = {};
    for (const [k, v] of Object.entries(entry.params)) rebuilt[k === line.name ? name : k] = v;
    entry.params = rebuilt;
    return "changed";
  }
  removeSetting(entry, line);
  if (target === "param") entry.params = { ...paramsOf(entry), [name]: text };
  else entry[target] = text;
  return "changed";
}

// Adds a setting with empty text, in the position its kind takes: "changed", "duplicate" or "empty".
export function addSetting(entry, to) {
  const name = settingName(to);
  if (!name) return "empty";
  if (hasSetting(entry, name)) return "duplicate";
  const target = slotFor(entry, name);
  if (target === "param") entry.params = { ...paramsOf(entry), [name]: "" };
  else entry[target] = "";
  return "changed";
}

export function removeSetting(entry, line) {
  if (line.fixed) return;
  if (line.slot === "param") {
    if (!plainObject(entry.params)) return;
    delete entry.params[line.name];
    if (!Object.keys(entry.params).length) delete entry.params;
  } else slotKeys(entry, line.slot).forEach((k) => delete entry[k]);
}

// Sets a line's text as typed; "" is kept so the line stays while it is edited.
export function setSettingText(entry, line, text) {
  if (line.slot === "param") { entry.params[line.name] = text; return; }
  if (kindLetter(entry) === "P") { entry.value = text; return; }
  const keys = slotKeys(entry, line.slot);
  entry[keys.length ? keys[keys.length - 1] : line.slot] = text;
}

// Edits a part's AC magnitude or phase. A blank magnitude leaves "ac": "" (phase dropped); a phase
// needs a magnitude; with no phase the AC is the magnitude alone.
export function setSettingAc(entry, field, text) {
  const keys = slotKeys(entry, "ac");
  const key = keys.length ? keys[keys.length - 1] : "ac";
  keys.filter((k) => k !== key).forEach((k) => delete entry[k]);
  const value = entry[key];
  let mag = plainObject(value) ? value.mag : value;
  let phase = plainObject(value) ? value.phase : undefined;
  if (field === "mag") {
    if (text === "") { entry[key] = ""; return; }
    mag = text;
  } else {
    if (mag === undefined || mag === "") return;
    phase = text === "" ? undefined : text;
  }
  entry[key] = phase === undefined ? mag : { mag, phase };
}

// The kinds (E, M, P, in that order) the netlist lists `name` as, case-insensitively.
export function resolveKinds(name, netlist) {
  const n = String(name ?? "").trim().toLowerCase();
  if (!n || !netlist || !netlist.available) return [];
  const has = (list) => list.some((x) => String(x).toLowerCase() === n);
  const kinds = [];
  if (has(netlist.components || [])) kinds.push("E");
  if (has(Object.keys(netlist.models || {}))) kinds.push("M");
  if (has(Object.keys(netlist.param_defs || {}))) kinds.push("P");
  return kinds;
}

// The settings that converting the entry to `kind` would drop (empty: the kind is allowed).
export function kindBlockers(entry, kind) {
  const from = kindLetter(entry);
  if (from === kind) return [];
  const set = (slot) => slotKeys(entry, slot).filter((k) => !isBlank(entry[k])).map(() => slot).slice(0, 1);
  const params = Object.keys(paramsOf(entry));
  if (from === "E" && kind === "M") return [...set("value"), ...set("dc"), ...set("ac")];
  if (from === "E" && kind === "P") return [...set("dc"), ...set("ac"), ...params];
  if (from === "M" && kind === "P") return params;
  if (from === "P" && kind === "M") return isBlank(entry.value) ? [] : ["value"];
  return [];
}

// Converts the entry in place (it stays the same object): the target name moves to the new kind's
// key, params carry between part and model, a non-empty value between part and .param.
export function convertEntry(entry, kind) {
  const from = kindLetter(entry);
  if (from === kind) return false;
  const name = targetOf(entry);
  const params = entry.params;
  const valueKeys = from === "P" ? ["value"] : slotKeys(entry, "value");
  const value = valueKeys.length ? entry[valueKeys[valueKeys.length - 1]] : undefined;
  const rest = Object.fromEntries(Object.entries(entry).filter(([k]) =>
    !NAME_KEYS.includes(k) && k !== "params" && !SLOTS.includes(k.toLowerCase())));
  for (const k of Object.keys(entry)) delete entry[k];
  entry[KIND_KEY[kind]] = name;
  if (kind === "P") entry.value = isBlank(value) ? "" : value;
  if (kind === "E" && !isBlank(value)) entry.value = value;
  if (kind !== "P" && from !== "P" && params !== undefined) entry.params = params;
  Object.assign(entry, rest);
  return true;
}

// The kind for a new entry from the add row: the picked suggestion's, else what the netlist lists
// the name as (part, then model, then .param), else a .param (a new variable).
export const kindForNewTarget = (name, picked, netlist) => picked || resolveKinds(name, netlist)[0] || "P";
export const newEntry = (kind, name) => (kind === "E" ? { ref: name } : kind === "M" ? { model: name } : { param: name, value: "" });

// Moves list[from] to the boundary `to` (0..length, counted before it is taken out). Returns
// whether the order changed: the two boundaries next to the entry are no-ops.
export function moveEntry(list, from, to) {
  if (to === from || to === from + 1 || to < 0 || to > list.length) return false;
  const [item] = list.splice(from, 1);
  list.splice(to > from ? to - 1 : to, 0, item);
  return true;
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
  if (study.type === "op") return ".op";
  if (study.type === "ac") return `.ac ${shown(a.variation)} ${shown(a.points)} ${shown(a.fstart)} ${shown(a.fstop)}`;
  let text = `.tran ${shown(a.tstep)} ${shown(a.tstop)}`;
  if (a.tstart !== undefined && a.tstart !== null && a.tstart !== "") text += ` ${a.tstart}`;
  if (a.uic === true) text += " uic";
  return text;
}

// --- copying a study and changing its type ---
export const NEW_TRAN_ANALYSIS = { tstep: "1u", tstop: "1m" };
export const NEW_AC_ANALYSIS = { variation: "dec", points: 20, fstart: "10", fstop: "1Meg" };

// The name of a copy: `<base> (copy)`, or `<base> (copy N)` with the lowest free N >= 2. The base is the
// name without a trailing " (copy)" / " (copy N)"; a blank name is "Untitled" (what the list shows).
export function copyName(name, takenNames) {
  const base = String(name ?? "").replace(/ \(copy(?: \d+)?\)$/, "") || "Untitled";
  const taken = new Set(takenNames);
  let candidate = `${base} (copy)`;
  for (let n = 2; taken.has(candidate); n++) candidate = `${base} (copy ${n})`;
  return candidate;
}

const blankText = (value) => value === undefined || value === null || String(value).trim() === "";
const acMagnitude = (value) => (value !== null && typeof value === "object" ? value.mag : value);
// Whether a source of the study has an AC magnitude: a harness source's AC, or the ac setting of a V or I part entry.
export function hasAcSource(study) {
  const keyed = (obj) => Object.keys(obj).filter((k) => k.toLowerCase() === "ac").map((k) => obj[k]);
  const has = (obj) => keyed(obj).some((v) => !blankText(acMagnitude(v)));
  const sources = Array.isArray(study.sources) ? study.sources : [];
  if (sources.some((s) => s && typeof s === "object" && has(s))) return true;
  const parts = Array.isArray(study.parameters) ? study.parameters : [];
  return parts.some((p) => p && typeof p === "object" && typeof p.ref === "string" && /^[vi]/i.test(p.ref.trim()) && has(p));
}

// The study's current probes that an AC study cannot take: device currents (listed by the netlist but
// not as branch currents). A harness source's V<name> is a branch. Unknown entries and an unavailable
// netlist are not reported (the run refuses them).
export function invalidAcCurrents(study, netlist) {
  if (!netlist || !netlist.available) return [];
  const branch = new Set((netlist.branch_currents || []).map(lowered));
  const device = new Set((netlist.currents || []).map(lowered).filter((e) => !branch.has(e)));
  const harness = new Set((Array.isArray(study.sources) ? study.sources : []).map((s) => lowered(`V${s && s.name}`)));
  return probesOf(study, "current").filter((p) => device.has(lowered(p)) && !harness.has(lowered(p)));
}

// Changes `study`'s type in place, keeping each type's analysis in `memory` (study id -> type -> analysis)
// so choosing a type again brings back what it last had. op has no analysis.
export function withAnalysisForType(study, type, memory) {
  const clone = (v) => JSON.parse(JSON.stringify(v));
  const kept = memory[study.id] || (memory[study.id] = {});
  if (study.analysis !== undefined) kept[study.type] = clone(study.analysis);
  study.type = type;
  const defaults = { tran: NEW_TRAN_ANALYSIS, ac: NEW_AC_ANALYSIS }[type];
  if (!defaults) delete study.analysis;
  else study.analysis = type in kept ? clone(kept[type]) : { ...defaults };
  return study;
}
export function probesSummary(study) {
  const v = probesOf(study, "voltage").length;
  const i = probesOf(study, "current").length;
  return `(${v}V, ${i}I)`;
}
export const parametersSummary = (study) => `(${copyableParameters(study).length})`;
export const sourcesSummary = (study) => `(${Array.isArray(study.sources) ? study.sources.length : 0})`;

// A button that opens a menu of `items` ([{ key, text, title? }]); choosing one emits `pick` with its key.
// The menu lives in <body> (position: fixed), so the panel's scrolling never clips it; it closes on an
// outside click, a scroll outside it, a resize, Escape (focus back on the button) or Tab. Arrow keys,
// Home and End move; Enter or Space chooses. The button's content is the default slot.
const MENU_ROW = 26, MENU_MAX = 260;
export const MenuButton = {
  props: { label: String, items: { type: Array, default: () => [] }, buttonClass: { type: [String, Object, Array], default: "" }, title: String, active0: { type: Number, default: 0 } },
  emits: ["pick"],
  data() { return { open: false, active: 0, pos: null }; },
  computed: {
    menuStyle() {
      if (!this.pos) return null;
      const px = (v) => (v === null ? "auto" : `${v}px`);
      return { left: "auto", right: px(this.pos.right), top: px(this.pos.top), bottom: px(this.pos.bottom),
        maxWidth: px(this.pos.maxWidth), maxHeight: px(this.pos.maxHeight) };
    },
  },
  watch: { "items.length"(n) { if (!n) this.close(false); } },
  beforeUnmount() { this.close(false); },
  methods: {
    toggle() { if (this.open) this.close(true); else this.openMenu(); },
    openMenu() {
      const button = this.$refs.button;
      if (!button || !this.items.length) return;
      const b = button.getBoundingClientRect();
      const width = document.documentElement.clientWidth, height = document.documentElement.clientHeight;
      const below = height - b.bottom - 8, above = b.top - 8;
      const tall = Math.min(this.items.length * MENU_ROW + 8, MENU_MAX);
      const up = tall > below && above > below;
      this.pos = { right: width - b.right, top: up ? null : b.bottom + 2, bottom: up ? height - b.top + 2 : null,
        maxWidth: Math.max(b.right - 8, 120), maxHeight: Math.max(Math.min(MENU_MAX, up ? above : below), 60) };
      this.active = Math.min(Math.max(this.active0, 0), this.items.length - 1);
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
      const last = this.items.length - 1;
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
      const chosen = this.items[i];
      this.close(true);
      if (chosen) this.$emit("pick", chosen.key);
    },
  },
  template: `<span class="menu-button">
      <button ref="button" type="button" :class="buttonClass" :title="title ?? label" :aria-label="label" aria-haspopup="menu"
              :aria-expanded="open" @click="toggle" @keydown.down.prevent="openMenu"><slot/></button>
      <Teleport to="body">
        <ul v-if="open" ref="menu" class="combo-list copy-menu" role="menu" :aria-label="label" :style="menuStyle" @keydown="onKey">
          <li v-for="(item, i) in items" :key="String(item.key)" role="menuitem" tabindex="-1" :class="{ active: i === active }"
              :title="item.title || item.text" @click="choose(i)" @mousemove="i !== active && activate(i)">{{ item.text }}<span v-if="item.note" class="note">{{ item.note }}</span></li>
        </ul>
      </Teleport>
    </span>`,
};

// "Copy … from…": an icon button whose menu lists the other studies that have something to
// copy, each with a count of it. `candidates`: [{ id, name, count }]; choosing one emits its id.
export const CopyFrom = {
  components: { Icon, MenuButton },
  props: { label: String, candidates: { type: Array, default: () => [] } },
  emits: ["pick"],
  computed: {
    name() { return `${this.label}\u2026`; },
    items() { return this.candidates.map((c) => ({ key: c.id, text: `${c.name} (${c.count})` })); },
  },
  template: `<span v-if="candidates.length" class="copy-from">
      <MenuButton :label="name" :items="items" button-class="icon-button" @pick="$emit('pick', $event)"><Icon name="content_copy"/></MenuButton>
    </span>`,
};

// A config panel section: a title bar (expand/collapse toggle, title, muted summary, actions slot)
// over a body. Collapsed state belongs to the App (remembered per browser); this emits `toggle`.
export const ConfigSection = {
  components: { Icon },
  // summaryWarn highlights the summary; summaryTitle replaces its tooltip (the summary itself by default).
  props: { id: { type: String, required: true }, title: { type: String, required: true }, summary: { type: String, default: "" }, collapsed: Boolean,
    summaryWarn: Boolean, summaryTitle: String },
  emits: ["toggle"],
  computed: { toggleName() { return `${this.collapsed ? "Expand" : "Collapse"} ${this.title}`; } },
  template: `<section class="config-section" :class="{ collapsed }">
      <h3 class="section-bar">
        <button type="button" class="section-toggle" :aria-expanded="!collapsed" :aria-controls="'section-' + id"
                :aria-label="toggleName" :title="toggleName" @click="$emit('toggle', id)"><Icon :name="collapsed ? 'expand_circle_down' : 'expand_circle_up'"/></button>
        <span class="section-title">{{ title }}</span>
        <span class="section-summary" :class="{ warn: summaryWarn }" :title="summaryTitle || summary">{{ summary }}</span>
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
  inject: { undoable: { default: () => (label, fn) => fn() } },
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
    remove(index) {
      this.message = "";
      const probe = this.probes[index];
      this.undoable(`remove probe ${this.kind === "current" ? "I" : "V"}(${probe})`, () => this.apply((list) => { list.splice(index, 1); return "removed"; }));
    },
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

// The study's parameters as one grid: handle | kind | target | setting = value | remove, one line
// per setting, then an add row. `entries` is read-only here (edits to an entry's settings mutate that
// entry, as the old editor did); adding, removing and moving entries is emitted as `edit(fn)`, where
// `fn(list)` gets the study's list. `editors` is useStudyEditors' result (suggestions, autopopulate,
// reset, warnings).
const NAME_HINT = "This param has a setting but no name: name it, or clear the setting to leave it out.";
const SETTING_HINT = "This setting is empty: give it a value, or remove it.";
const SOURCE_VALUE_HINT = "V and I elements are set with dc/ac; remove this.";
const NOT_SOURCE_HINT = "Only V and I elements take dc/ac; netlistmod will reject this. Remove it.";
const KIND_TITLE = { E: "Part (element) entry", M: "Model entry", P: ".param entry" };
const entryIds = new WeakMap();
let nextEntryId = 1;
const ENTRY_DRAG_PX = 4; // how far the pointer moves before a press on a handle becomes a drag

// Reordering rows by a handle, shared by the parameter grid and the source table. `host.drag` holds
// the drag state ({ from, active, to, barY } or null) for the template: dim `from`, draw the drop bar
// at `barY` (relative to the container) while `to` is set. `opts`: container() and rows() elements,
// count(), and move(from, to) which applies moveEntry's boundary move and returns whether it moved.
export function createRowDrag(host, opts) {
  let onMove = null, onUp = null, onKey = null;
  function end() {
    if (onMove) window.removeEventListener("pointermove", onMove);
    if (onUp) window.removeEventListener("pointerup", onUp);
    if (onKey) window.removeEventListener("keydown", onKey, true);
    onMove = onUp = onKey = null;
    if (typeof document !== "undefined") document.body.classList.remove("dragging-entry");
    host.drag = null;
  }
  // ArrowUp/ArrowDown on a handle: one place; returns whether it moved (the caller refocuses).
  function key(index, event) {
    if (event.key !== "ArrowUp" && event.key !== "ArrowDown") return false;
    event.preventDefault();
    const to = event.key === "ArrowUp" ? index - 1 : index + 2;
    if (to < 0 || to > opts.count()) return false;
    return opts.move(index, to);
  }
  function track(event) {
    const d = host.drag;
    if (!d) return;
    if (!d.active) {
      if (Math.hypot(event.clientX - d.x, event.clientY - d.y) < ENTRY_DRAG_PX) return;
      d.active = true;
      document.body.classList.add("dragging-entry");
    }
    event.preventDefault();
    const box = opts.container().getBoundingClientRect();
    const boxes = opts.rows().map((el) => el.getBoundingClientRect());
    const ys = boxes.map((b) => b.top).concat(boxes.length ? [boxes[boxes.length - 1].bottom] : []);
    const inside = event.clientX >= box.left - 16 && event.clientX <= box.right + 16
      && event.clientY >= (ys[0] ?? box.top) - 16 && event.clientY <= (ys[ys.length - 1] ?? box.bottom) + 16;
    let best = null;
    if (inside) ys.forEach((y, k) => { if (best === null || Math.abs(event.clientY - y) < Math.abs(event.clientY - ys[best])) best = k; });
    d.to = best !== null && best !== d.from && best !== d.from + 1 ? best : null;
    d.barY = d.to !== null ? ys[d.to] - box.top : 0;
  }
  function drop() {
    const d = host.drag;
    if (d && d.active && d.to !== null) opts.move(d.from, d.to);
    end();
  }
  function start(index, event) {
    if (event.button !== 0) return;
    end();
    host.drag = { from: index, x: event.clientX, y: event.clientY, active: false, to: null, barY: 0 };
    onMove = track;
    onUp = drop;
    onKey = (e) => { if (e.key === "Escape") { e.preventDefault(); end(); } };
    window.addEventListener("pointermove", onMove);
    window.addEventListener("pointerup", onUp);
    window.addEventListener("keydown", onKey, true);
  }
  return { start, key, end };
}

export const ParameterGrid = {
  components: { Combo, ExprInput, Icon, MenuButton },
  props: { entries: { type: Array, default: () => [] }, editors: { type: Object, required: true } },
  emits: ["edit"],
  inject: { undoable: { default: () => (label, fn) => fn() } },
  // `focused`: the id of the entry holding focus (ids, not entries: data would hand back a proxy).
  data() { return { focused: null, message: "", drag: null }; },
  created() {
    this.rowDrag = createRowDrag(this, {
      container: () => this.$el,
      rows: () => [...this.$el.querySelectorAll(":scope > .pentry")],
      count: () => this.entries.length,
      move: (from, to) => {
        let moved = false;
        this.undoable(`move entry ${String(targetOf(this.entries[from])).trim() || from + 1}`, () => this.$emit("edit", (list) => { moved = moveEntry(list, from, to); }));
        return moved;
      },
    });
  },
  beforeUnmount() { this.endDrag(); },
  methods: {
    KINDS: () => ["E", "M", "P"],
    kindLetter, targetOf, acKnown, acPart, settingText,
    targetLabel(entry) { return ({ E: 'Part ref', M: 'Model', P: '.param name' })[kindLetter(entry)]; },
    kindTitle(entry) {
      const k = kindLetter(entry);
      return `${KIND_TITLE[k]}. Change the kind here.`;
    },
    kindOptionTitle(entry, kind) {
      const blockers = kindBlockers(entry, kind);
      return blockers.length ? `Remove ${blockers.join(", ")} first: a ${KIND_WORD[kind]} entry can't keep ${blockers.length > 1 ? "them" : "it"}.` : KIND_TITLE[kind];
    },
    blocked(entry, kind) { return kindBlockers(entry, kind).length > 0; },
    idOf(entry) {
      const raw = toRaw(entry);
      if (!entryIds.has(raw)) entryIds.set(raw, nextEntryId++);
      return entryIds.get(raw);
    },
    isFocused(entry) { return this.focused === this.idOf(entry); },
    // An entry's lines, plus its "+ param" line while it has focus (or as its only line).
    rowsOf(entry) {
      // `vkey` renders a param line by position, so renaming it keeps its inputs (and Tab's focus).
      let n = 0;
      const lines = entrySettings(entry).map((l) => ({ ...l, vkey: l.slot === "param" ? `param#${n++}` : l.key }));
      if (kindLetter(entry) !== "P" && (!lines.length || this.isFocused(entry))) lines.push({ key: "add", vkey: "add", add: true, name: "" });
      return lines;
    },
    label(entry) { const t = String(targetOf(entry)).trim(); return t ? " " + t : ""; },
    text(entry, line) { const v = settingText(entry, line); return v === undefined || v === null ? "" : (typeof v === "object" ? v : String(v)); },
    // The tooltip of a line that needs attention, or "".
    lineWarning(entry, line) {
      const kind = kindLetter(entry);
      const text = settingText(entry, line);
      const blank = line.slot === "ac" && acKnown(text) ? isBlank(acPart(text, "mag")) : isBlank(text);
      if (line.ambiguous) return `A param named ${line.name} is ambiguous here; rename it.`;
      if (line.slot === "param" && missingName(line.name, text)) return NAME_HINT;
      if (kind === "E" && line.slot === "value" && this.editors.isSource(entry.ref) && !blank) return SOURCE_VALUE_HINT;
      if (kind === "E" && (line.slot === "dc" || line.slot === "ac") && !this.editors.isSource(entry.ref)) return NOT_SOURCE_HINT;
      if (blank && (kind !== "P" || !isBlank(entry.param))) return SETTING_HINT;
      return "";
    },
    targetWarning(entry) {
      if (kindLetter(entry) === "P" && missingName(entry.param, entry.value)) return "This .param has a value but no name: name it, or clear the value to leave it out.";
      return this.editors.kindMismatch(entry);
    },
    resetTitle(entry) { return kindLetter(entry) === "P" ? "Restore value to netlist value" : "Restore params to netlist values"; },

    // --- focus: the "+ param" line shows while focus is inside the entry ---
    focusIn(entry) { clearTimeout(this.blurTimer); this.focused = this.idOf(entry); },
    focusOut(event) {
      const box = event.currentTarget;
      if (event.relatedTarget && box.contains(event.relatedTarget)) return;
      clearTimeout(this.blurTimer);
      this.blurTimer = setTimeout(() => { if (!box.contains(document.activeElement)) this.focused = null; });
    },
    focusIn$(selector) { this.$nextTick(() => { const el = this.$el.querySelector(selector); if (el) el.focus(); }); },
    focusLine(entry, key) { this.focusIn$(`[data-entry="${this.idOf(entry)}"] [data-line="${CSS.escape(key)}"] .pvalue input`); },

    // --- edits ---
    setTarget(entry, text) { entry[({ E: "ref", M: "model", P: "param" })[kindLetter(entry)]] = text; },
    commitTarget(entry, text, was) {
      // The target changes as it is typed; `was` is its text on focus, which the sweep still names.
      const before = was !== undefined ? this.editors.lineSnapshot(entry, was) : [];
      if (kindLetter(entry) === "P") this.editors.fillParamValue(entry, text, was);
      else this.editors.autopopulateEntry(entry, text, was);
      this.editors.syncSweep(entry, before);
    },
    changeKind(entry, event) {
      const kind = event.target.value;
      if (this.blocked(entry, kind)) { event.target.value = kindLetter(entry); return; }
      const before = this.editors.lineSnapshot(entry);
      convertEntry(entry, kind);
      this.editors.syncSweep(entry, before);
    },
    // --- the axis cell: which sweep axis a line is on (blank: fixed) ---
    axisOf(entry, line) { return this.editors.axisOfLine(entry, line); },
    axisItems() { return this.editors.axisChoices().map((c) => ({ key: c.to === null ? "fixed" : String(c.to), text: c.label, note: c.note })); },
    axisLabel(entry, line) { return `Sweep axis of${this.label(entry)} ${kindLetter(entry) === "P" ? "" : (line.label || line.name)}`.trim(); },
    axisTitle(entry, line) {
      const at = this.axisOf(entry, line);
      if (!at) return "Fixed: not swept. Choose an axis to sweep this setting.";
      return `Swept on axis ${at.index + 1}${at.enabled ? "" : " (turned off)"}. Choose another axis, or Fixed.`;
    },
    pickAxis(entry, line, key) {
      const to = key === "fixed" ? null : key === "new" ? "new" : Number(key);
      this.editors.assignAxis(entry, line, to);
    },
    // A line's name commit; a row being re-rendered away can still blur, so check it is still there.
    renameLine(entry, line, text) {
      if (!entrySettings(entry).some((l) => l.key === line.key)) return;
      this.message = "";
      const before = this.editors.lineSnapshot(entry);
      const outcome = renameSetting(entry, line, text);
      if (outcome === "changed") this.editors.syncSweep(entry, before, { [line.name.toLowerCase()]: settingName(text).toLowerCase() });
      if (outcome === "duplicate") this.message = `${String(targetOf(entry)).trim() || "This entry"} already has ${String(text).trim()}`;
      else if (outcome === "refused" && !line.fixed) this.message = `${line.label || line.name} needs its name: remove the setting instead.`;
    },
    addLine(entry, text) {
      this.message = "";
      const name = settingName(text);
      const outcome = addSetting(entry, name);
      if (outcome === "duplicate") { this.message = `${String(targetOf(entry)).trim() || "This entry"} already has ${String(text).trim()}`; return; }
      if (outcome !== "changed") return;
      const line = entrySettings(entry).find((l) => l.name.toLowerCase() === name.toLowerCase());
      if (line) this.focusLine(entry, line.key);
    },
    setText(entry, line, text) { setSettingText(entry, line, text); },
    setAc(entry, field, text) { setSettingAc(entry, field, text); },
    removeLine(entry, line) {
      this.message = "";
      this.undoable(`remove setting ${line.name} of ${String(targetOf(entry)).trim() || "entry"}`, () => {
        const before = this.editors.lineSnapshot(entry).filter((l) => l.name === line.name.toLowerCase());
        removeSetting(entry, line);
        this.editors.syncSweep(entry, before);
      });
    },
    removeEntry(index) {
      this.message = "";
      this.undoable(`remove entry ${String(targetOf(this.entries[index])).trim() || index + 1}`, () => {
        const before = this.editors.lineSnapshot(this.entries[index]);
        this.$emit("edit", (list) => list.splice(index, 1));
        this.editors.syncSweep(null, before);
      });
    },
    // The add row: the picked suggestion's kind, else the netlist's, else a .param.
    addEntry(text) {
      this.message = "";
      const name = String(text).trim();
      if (!name) return;
      const { kinds } = this.editors.addRowOptions.value;
      const kind = kinds[name] || this.editors.kindsOf(name)[0] || "P";
      let created = null;
      this.$emit("edit", (list) => {
        list.push(newEntry(kind, name));
        created = list[list.length - 1];
        if (kind === "P") this.editors.fillParamValue(created, name);
        else {
          // A part starts with its netlist value (R1 a b 10k gives [value] = 10k); sources take dc/ac instead.
          const value = kind === "E" && !this.editors.isSource(name) ? this.editors.partValue(name) : null;
          if (value !== null) created.value = value;
          this.editors.autopopulateEntry(created, name);
        }
      });
      if (!created) return;
      const first = entrySettings(created)[0];
      if (first) this.focusLine(created, first.key);
      else { this.focused = this.idOf(created); this.focusIn$(`[data-entry="${this.idOf(created)}"] [data-line="add"] .pname input`); }
    },

    // --- reordering (see createRowDrag): arrow keys on the handle, or a pointer drag with a drop bar ---
    handleKey(index, event) {
      const entry = this.entries[index];
      if (this.rowDrag.key(index, event)) this.focusIn$(`[data-entry="${this.idOf(entry)}"] .phandle`);
    },
    startDrag(index, event) { this.rowDrag.start(index, event); },
    endDrag() { this.rowDrag.end(); },
  },
  template: `<div class="pgrid" role="group" aria-label="Parameters">
      <div v-for="(entry, i) in entries" :key="idOf(entry)" class="pentry" :data-entry="idOf(entry)"
           :class="{ dragged: drag && drag.active && drag.from === i }" @focusin="focusIn(entry)" @focusout="focusOut">
        <div v-for="(line, j) in rowsOf(entry)" :key="line.vkey" class="pline" :data-line="line.key">
          <span class="pcell phandle-cell">
            <button v-if="j === 0" type="button" class="phandle" title="Drag to reorder" :aria-label="'Move entry' + label(entry)"
                    @pointerdown="startDrag(i, $event)" @keydown="handleKey(i, $event)"><Icon name="drag_indicator"/></button>
          </span>
          <span class="pcell pkind">
            <select v-if="j === 0" class="kind-badge" :class="{ warn: !!editors.kindMismatch(entry) }" :value="kindLetter(entry)"
                    :title="editors.kindMismatch(entry) || kindTitle(entry)" :aria-label="'Kind of' + (label(entry) || ' entry')" @change="changeKind(entry, $event)">
              <option v-for="k in KINDS()" :key="k" :value="k" :disabled="blocked(entry, k)" :title="kindOptionTitle(entry, k)">{{ k }}</option>
            </select>
          </span>
          <span class="pcell ptarget">
            <template v-if="j === 0">
              <Combo :model-value="targetOf(entry)" :options="editors.targetOptions(entry, i)" :label="targetLabel(entry)"
                     :class="{ warn: !!targetWarning(entry) }" :title="targetWarning(entry)" commit-on-blur
                     @update:model-value="setTarget(entry, $event)" @commit="(text, was) => commitTarget(entry, text, was)" />
              <span class="entry-actions">
                <button v-if="editors.canReset(entry)" type="button" class="reset-params" @click="editors.resetEntry(entry)" :disabled="editors.resetIsNoop(entry)"
                        :title="resetTitle(entry)" :aria-label="resetTitle(entry)"><Icon name="restore_page"/></button>
                <button type="button" class="remove-entry" @click="removeEntry(i)" :title="'Remove entry' + label(entry)" :aria-label="'Remove entry' + label(entry)"><Icon name="delete"/></button>
              </span>
            </template>
          </span>
          <template v-if="line.add">
            <span class="pcell pname">
              <Combo model-value="" :options="editors.settingNameOptions(entry, null)" placeholder="+ param" :label="'Add param to' + (label(entry) || ' entry')"
                     commit-on-blur revert-on-escape @commit="addLine(entry, $event)" />
            </span>
            <span class="pcell peq"></span><span class="pcell pvalue"></span><span class="pcell paxis"></span><span class="pcell premove"></span>
          </template>
          <template v-else>
            <span class="pcell pname">
              <!-- a .param's one line is its value: the name cell stays blank -->
              <Combo v-if="!line.fixed" :model-value="line.label || line.name" :options="editors.settingNameOptions(entry, line.name)" :label="'Setting name ' + (line.label || line.name)"
                     :class="{ warn: line.ambiguous || (line.slot === 'param' && !line.name) }" commit-on-blur commit-empty revert-on-escape
                     @commit="renameLine(entry, line, $event)" />
            </span>
            <span class="pcell peq">=</span>
            <span class="pcell pvalue" :class="{ warn: !!lineWarning(entry, line) }" :title="lineWarning(entry, line)">
              <template v-if="line.slot === 'ac' && kindLetter(entry) === 'E'">
                <template v-if="acKnown(settingText(entry, line))">
                  <ExprInput class="ac-mag" :value="acPart(settingText(entry, line), 'mag')" @input="setAc(entry, 'mag', $event.target.value)" placeholder="mag" aria-label="AC" />
                  <span class="angle" aria-hidden="true">&ang;</span>
                  <ExprInput class="ac-phase" :value="acPart(settingText(entry, line), 'phase')" @input="setAc(entry, 'phase', $event.target.value)"
                         :disabled="!acPart(settingText(entry, line), 'mag')" placeholder="0" aria-label="AC phase" title="AC phase in degrees" />
                </template>
                <span v-else class="badge warn" title="This AC value is preserved but not editable here.">AC</span>
              </template>
              <ExprInput v-else :value="text(entry, line)" :exclude="kindLetter(entry) === 'P' ? String(targetOf(entry)) : ''" @input="setText(entry, line, $event.target.value)" placeholder="setting"
                     :aria-label="'Setting ' + line.name + (label(entry) ? ' of' + label(entry) : '')" />
            </span>
            <span class="pcell paxis">
              <MenuButton :label="axisLabel(entry, line)" :title="axisTitle(entry, line)" :items="axisItems()"
                          :button-class="{ 'axis-cell': true, swept: !!axisOf(entry, line), off: axisOf(entry, line) && !axisOf(entry, line).enabled }"
                          @pick="pickAxis(entry, line, $event)">{{ axisOf(entry, line) ? axisOf(entry, line).index + 1 : "" }}</MenuButton>
            </span>
            <span class="pcell premove">
              <button v-if="!line.fixed" type="button" @click="removeLine(entry, line)" :title="'Remove setting ' + (line.label || line.name)" :aria-label="'Remove setting ' + (line.label || line.name)"><Icon name="remove"/></button>
            </span>
          </template>
        </div>
      </div>
      <div class="pline padd">
        <span class="pcell phandle-cell"></span><span class="pcell pkind"></span>
        <span class="pcell ptarget padd-target">
          <Combo model-value="" :options="editors.addRowOptions.value.options" :notes="editors.addRowOptions.value.notes" placeholder="+ new" label="Add parameter entry"
                 commit-on-blur revert-on-escape @commit="addEntry" />
        </span>
      </div>
      <div v-if="message" class="probe-message" role="status">{{ message }}</div>
      <div v-if="drag && drag.active && drag.to !== null" class="drop-bar" :style="{ top: drag.barY + 'px' }"></div>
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
export function useStudyEditors({ config, study, netlist, copyPrompt, functions, undoable = (label, fn) => fn() }) {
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

  // Reset a part's or model's params, or a .param's value, to the netlist's: one undo step.
  function resetEntry(parameter) {
    if (isParamEntry(parameter)) {
      const value = paramDefValue(parameter.param);
      if (value === null || parameter.value === value) return;
      undoable(`reset ${targetOf(parameter)}`, () => { parameter.value = value; });
      return;
    }
    const values = partValues(parameter);
    if (!values || sameParams(parameter.params, values)) return;
    undoable(`reset ${targetOf(parameter)}`, () => { parameter.params = resetParams(values); });
  }

  // A probe table's edit: `fn` rewrites the kind's list (created, or upgraded from the list form, only now).
  function editProbes(kind, fn) { fn(editableProbes(study.value, kind)); }
  // A parameter grid edit that adds, removes or moves entries: `fn` gets the study's list (created only now).
  function editParameters(fn) {
    if (!study.value.parameters) study.value.parameters = [];
    fn(study.value.parameters);
  }
  // Setting names to suggest on a grid line (`name` is the line's own, or null for "+ param"):
  // a part's value or dc/ac (by its ref) and its netlist params; a model's params; none for a .param.
  function settingNameOptions(entry, name) {
    const kind = kindLetter(entry);
    if (kind === "P") return [];
    if (kind === "M") return paramNameOptions(entry, name ?? undefined);
    const values = partValues(entry);
    const base = [...(isSource(entry.ref) ? ["dc", "ac"] : [VALUE_LABEL]), ...Object.keys(values || {})];
    const taken = entrySettings(entry).map((l) => l.name).filter((n) => n !== settingName(name ?? ""));
    return base.filter((o) => !taken.some((t) => sameName(t, settingName(o))));
  }
  // Suggestions for an entry's target, by kind (index -1: a new entry, so nothing is its own).
  const targetOptions = (entry, index) => ({ E: refOptions, M: modelOptions, P: paramDefOptions })[kindLetter(entry)](index);
  // The add row's one list: unused part refs, models and .params, each once (part, model, .param first).
  const addRowOptions = computed(() => {
    if (!study.value) return { options: [], notes: {}, kinds: {} };
    const kinds = {};
    for (const [kind, list] of [["E", refOptions(-1)], ["M", modelOptions(-1)], ["P", paramDefOptions(-1)]]) {
      for (const name of list) if (!(name in kinds)) kinds[name] = kind;
    }
    const options = Object.keys(kinds);
    return { options, kinds, notes: Object.fromEntries(options.map((o) => [o, KIND_WORD[kinds[o]]])) };
  });
  const kindsOf = (name) => resolveKinds(name, netlist.value);
  // The value written on a part's element line (designator matched case-insensitively), or null.
  function partValue(ref) {
    const values = (netlist.value && netlist.value.available && netlist.value.values) || {};
    const key = Object.keys(values).find((k) => sameName(k, String(ref ?? "").trim()));
    return key === undefined ? null : values[key];
  }
  // Why an entry's kind disagrees with the netlist ("R1 is a part in the netlist, not a .param"), or "".
  function kindMismatch(entry) {
    const name = String(targetOf(entry)).trim();
    const kinds = kindsOf(name);
    const own = kindLetter(entry);
    if (!kinds.length || kinds.includes(own)) return "";
    return `${name} is a ${kinds.map((k) => KIND_WORD[k]).join(" and a ")} in the netlist, not a ${KIND_WORD[own]}`;
  }
  const isSource = (ref) => /^[vi]/i.test(ref || "");
  // Harness source AC: edit one field of an AC value. Clearing the magnitude removes the AC (phase too); a phase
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
  const sourceAcKeys = (source) => Object.keys(source).filter((k) => k.toLowerCase() === "ac");
  const sourceAcValue = (source) => { const keys = sourceAcKeys(source); return keys.length ? source[keys[keys.length - 1]] : undefined; };
  const sourceAc = (source, field) => acPart(sourceAcValue(source), field);
  const setSourceAc = (source, field, text) => editAc(source, sourceAcKeys(source), "AC", field, text);
  const sourceAcKnown = (source) => acKnown(sourceAcValue(source));
  // "AC 1 90"-style text for read-only views.
  const acText = (value) => (value === undefined ? "" : acPart(value, "mag") + (acPart(value, "phase") ? ` ${acPart(value, "phase")}°` : ""));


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
  const addSource = (name) => appendSource(study.value, name);
  function removeSource(index) {
    undoable(`remove source ${study.value.sources[index].name || index + 1}`, () => {
      study.value.sources.splice(index, 1);
      if (!study.value.sources.length) delete study.value.sources;
    });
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
    if (from) undoable(`copy probes from ${studyLabel(from)}`, () => mergeProbes(study.value, from));
  }
  function copyParameters(id) {
    const from = studyById(id);
    const target = study.value;
    const incoming = from ? deepCopy(copyableParameters(from)) : [];
    startCopy("parameters", incoming, parameterClashes(target.parameters || [], incoming), ["skip", "overwrite"], (mode) => undoable(`copy parameters from ${studyLabel(from)}`, () => {
      if (!target.parameters) target.parameters = [];
      mergeParameters(target.parameters, incoming, mode);
    }));
  }
  function copySources(id) {
    const from = studyById(id);
    const target = study.value;
    const incoming = from && Array.isArray(from.sources) ? deepCopy(from.sources) : [];
    startCopy("sources", incoming, sourceClashes(target.sources || [], incoming), ["skip", "overwrite", "both"], (mode) => undoable(`copy sources from ${studyLabel(from)}`, () => {
      if (!target.sources) target.sources = [];
      mergeSources(target.sources, incoming, mode);
      if (!target.sources.length) delete target.sources;
    }));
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
  function removePoint(source, i) { undoable(`remove point ${i + 1} of ${source.name || "source"}`, () => source.stimulus.points.splice(i, 1)); }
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

  // --- sweeps: each swept setting is a grid line (see sweep.js for the keys and edits) ---
  // The key of an entry's line; `name` stands in for the entry's target (its text before an edit).
  const keyOfLine = (entry, line, name) => sw.lineKey(kindLetter(entry), String(name ?? targetOf(entry)).trim(), line);
  // Every key a line of the study sets, in grid order.
  const allLineKeys = () => (study.value.parameters || []).filter(plainObject).flatMap((e) => entrySettings(e).map((l) => keyOfLine(e, l)));
  // The axis a grid line is on, as { index, enabled }, or null when it is fixed. Only the first line in
  // grid order with a key is linked, so a duplicate entry shows no axis.
  function axisOfLine(entry, line) {
    const sweep = study.value && study.value.sweep;
    if (!Array.isArray(sweep) || !sweep.length) return null;
    const key = keyOfLine(entry, line);
    for (const other of study.value.parameters || []) {
      if (!plainObject(other)) continue;
      if (toRaw(other) === toRaw(entry)) break;
      if (entrySettings(other).some((l) => keyOfLine(other, l) === key)) return null;
    }
    const at = sw.findTarget(sweep, key);
    return at ? { index: at.axis, enabled: sw.isEnabled(sweep[at.axis]) } : null;
  }
  // The axis menu's choices for a line: each axis (with its column names), then new axis, then fixed.
  function axisChoices() {
    const sweep = (study.value && study.value.sweep) || [];
    return [
      ...sweep.map((axis, i) => ({ to: i, label: `Axis ${i + 1}`, note: (axis.targets || []).map(sw.displayName).join(", ") })),
      { to: "new", label: "New axis", note: "" },
      { to: null, label: "Fixed", note: "" },
    ];
  }
  // The netlist's value for a line's setting, or null: a .param's definition, a part's value, a
  // part or model param. A source's dc and ac have none.
  function netlistNominal(entry, line) {
    const kind = kindLetter(entry);
    if (kind === "P") return paramDefValue(entry.param);
    if (kind === "E" && line.slot === "value") return partValue(entry.ref);
    if (line.slot !== "param") return null;
    const values = partValues(entry) || {};
    const key = Object.keys(values).find((k) => sameName(k, line.name));
    return key === undefined ? null : values[key];
  }
  // A line's value as one sweep value: its text, or an AC value's magnitude.
  function lineNominal(entry, line) {
    const v = settingText(entry, line);
    if (v === undefined || v === null) return "";
    return typeof v === "object" ? acPart(v, "mag") : String(v);
  }
  // Puts a line on axis `to` (an index, "new", or null for fixed); an empty value is filled from the netlist first.
  function assignAxis(entry, line, to) {
    if (to !== null && isBlank(lineNominal(entry, line))) {
      const value = netlistNominal(entry, line);
      if (value !== null) {
        if (line.slot === "ac" && kindLetter(entry) === "E") setSettingAc(entry, "mag", value);
        else setSettingText(entry, line, value);
      }
    }
    sw.assignLine(study.value, sw.targetForLine(kindLetter(entry), String(targetOf(entry)).trim(), line), to, lineNominal(entry, line));
    if (to === "new") markNewAxis(study.value.sweep[study.value.sweep.length - 1]);
    else if (typeof to === "number" && study.value.sweep && (study.value.sweep[to]?.targets || []).length > 1) markNewAxis(study.value.sweep[to]);
  }
  const lineSnapshot = sweepSnapshot;
  const syncSweep = (entry, before, renamed) => { if (study.value) syncSweepLines(study.value, entry, before, renamed); };
  // The Sweep section's view of the study.
  const sweepUnlinked = () => sw.unlinkedTargets(study.value && study.value.sweep, study.value ? allLineKeys() : []);
  // Adds the grid line an unlinked target names: to the study's entry for its target, else a new entry.
  function linkTarget(target) {
    const kind = "model" in target ? "M" : "ref" in target ? "E" : "P";
    const name = kind === "M" ? target.model : kind === "E" ? target.ref : target.param;
    editParameters((list) => {
      let entry = list.find((e) => plainObject(e) && kindLetter(e) === kind && sameName(String(targetOf(e)).trim(), name));
      if (!entry) { list.push(newEntry(kind, name)); entry = list[list.length - 1]; }
      const setting = kind === "P" ? "value" : kind === "M" ? target.param : target.field || target.param;
      if (kind !== "P") {
        const exists = entrySettings(entry).some((l) => sw.lineKey(kind, name, l) === sw.targetKey(target));
        if (!exists) {
          if (kind === "E" && target.field) entry[target.field] = "";
          else entry.params = { ...paramsOf(entry), [setting]: "" };
        }
      }
      const line = entrySettings(entry).find((l) => sw.lineKey(kind, name, l) === sw.targetKey(target));
      if (line && isBlank(lineNominal(entry, line))) {
        const value = netlistNominal(entry, line);
        if (value !== null) setSettingText(entry, line, value);
      }
    });
  }

  return {
    keyOfLine, axisOfLine, axisChoices, assignAxis, lineSnapshot, syncSweep, sweepUnlinked, linkTarget, netlistNominal,
    fnOf, stimulusKnown, stimulusType, summaryOf, setFunction, stimulusValue, setStimulusParam, positionalParams, namedParams,
    gapWarnings, pointText, setPoint, addPoint, removePoint, importPoints, noticeFor,
    probeOptions, currentOptions, refOptions, editParameters, settingNameOptions, targetOptions, addRowOptions, kindsOf, kindMismatch, partValue, fillParamValue, models, isModelEntry, isParamEntry, paramDefOptions, paramDefs, modelOptions, paramNameOptions, editProbes, isSource,
    autopopulateEntry, resetEntry, canReset, resetIsNoop,
    sourceAc, setSourceAc, sourceAcKnown, sourceAcValue, acText, setPoints, pointsLabel,
    analysisValue, setAnalysis, setUic, dcValue, setDc, sourceNets, unknownNet, nameClash, addSource, removeSource,
    probeCopyCandidates, parameterCopyCandidates, sourceCopyCandidates, copyProbes, copyParameters, copySources,
  };
}

// Editing the config's project-wide `simulator` object (compatibility mode and solver options).
// Empty parts are removed so an unset config saves without a `simulator` key; an untouched value
// keeps its loaded JSON type, as for source DC. `choices` is GET /api/simulator's compatibility.
export function useSimulatorEditor({ config, choices, undoable = (label, fn) => fn() }) {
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
    undoable(`remove option ${name || "(blank)"}`, () => {
      delete config.value.simulator.options[name];
      tidy();
    });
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

// The study's sweep, one block per axis in order: handle | enabled | number | name | mode | range or
// count | remove, then a values table for a list (one column per target, one row per point). Edits
// change `study.sweep` in place (sweep.js); which settings are on which axis is chosen in the
// parameter grid's axis cells. `editors` is useStudyEditors' result (unlinked targets, linkTarget).
const axisIds = new WeakMap();
let nextAxisId = 1;
const MODES = [["lin", "lin"], ["log", "log"], ["step", "step"], ["list", "list"]];
// Zipped axes made in this session (a new axis, or a line zipped onto one): they start open; every other
// zipped axis starts folded. A one-target axis is always open.
const newAxes = new WeakSet();
export const markNewAxis = (axis) => { if (axis) newAxes.add(toRaw(axis)); };
export const SweepEditor = {
  components: { ExprInput, Icon },
  props: { study: { type: Object, required: true }, editors: { type: Object, required: true } },
  inject: { undoable: { default: () => (label, fn) => fn() } },
  data() { return { drag: null, open: {} }; },
  created() {
    this.rowDrag = createRowDrag(this, {
      container: () => this.$el,
      rows: () => [...this.$el.querySelectorAll(":scope > .saxis")],
      count: () => this.axes.length,
      move: (from, to) => {
        let moved = false;
        this.undoable(`move sweep axis ${from + 1}`, () => { moved = moveEntry(this.study.sweep, from, to); });
        return moved;
      },
    });
  },
  beforeUnmount() { this.rowDrag.end(); },
  computed: {
    axes() { return Array.isArray(this.study.sweep) ? this.study.sweep : []; },
    clashes() { return sw.nameClashes(this.study); },
    unlinked() {
      const out = {};
      for (const u of this.editors.sweepUnlinked()) out[`${u.axis}:${u.target}`] = u;
      return out;
    },
  },
  methods: {
    MODES: () => MODES,
    idOf(axis) {
      const raw = toRaw(axis);
      if (!axisIds.has(raw)) axisIds.set(raw, nextAxisId++);
      return axisIds.get(raw);
    },
    enabled: sw.isEnabled,
    mode: sw.axisMode,
    columnName: sw.columnName,
    generatedName: sw.generatedName,
    summary: sw.axisSummary,
    shown: sw.displayValue,
    rows(axis) {
      const values = Array.isArray(axis.values) ? axis.values : [];
      return axis.targets.length <= 1 ? values.map((v) => [v]) : values.map((r) => (Array.isArray(r) ? r : [r]));
    },
    isOpen(axis) { if (axis.targets.length <= 1) return true; const id = this.idOf(axis); return id in this.open ? this.open[id] : newAxes.has(toRaw(axis)); },
    toggleOpen(axis) { this.open = { ...this.open, [this.idOf(axis)]: !this.isOpen(axis) }; },
    zipLabel(axis) { return axis.targets.map(sw.displayName).join(", "); },
    zipTitle(axis) { return "Zipped (move together, one row per point): " + axis.targets.map((t) => this.pairText(t)).join(", "); },
    pairText(target) { const d = sw.displayName(target), c = sw.columnName(target); return d === c ? c : `${d} (${c})`; },
    clash(a, t) { return this.clashes[`${a}:${t}`] || ""; },
    unlinkedAt(a, t) { return this.unlinked[`${a}:${t}`] || null; },
    nameTitle(a, t, target) {
      if (this.clash(a, t)) return this.clash(a, t) + " Change name in the config file.";
      if (this.unlinkedAt(a, t)) return `No parameter sets ${sw.columnName(target)}; add one so its nominal value is shown.`;
      const generated = sw.generatedName(target);
      return sw.columnName(target) === generated ? `Column name ${generated}` : `Column name ${sw.columnName(target)} (generated: ${generated}); change name in the config file.`;
    },
    setLabel(target, event) { sw.setTargetLabel(target, event.target.value); event.target.value = target.label || ""; },
    toggleEnabled(axis) { sw.setEnabled(axis, !sw.isEnabled(axis)); },
    setMode(axis, event) { sw.setMode(axis, event.target.value); },
    rangeValue(axis, key) { return this.shown(axis[key]); },
    rangeBad: sw.rangeFieldBad,
    setRange(axis, key, event) { sw.setRangeField(axis, key, event.target.value); event.target.value = this.rangeValue(axis, key); },
    listText: sw.listText,
    listBad(axis) { return !Array.isArray(axis.values) || !axis.values.length; },
    setList(axis, event) { sw.setListText(axis, event.target.value); event.target.value = sw.listText(axis); },
    setItem(axis, row, column, event) { sw.setItem(axis, row, column, event.target.value); },
    addPoint(axis) { sw.addRow(axis); },
    removeRow(axis, row) { this.undoable(`remove row ${row + 1} of sweep axis ${this.axes.indexOf(axis) + 1}`, () => sw.removeRow(axis, row)); },
    removeAxis(a) { this.undoable(`remove sweep axis ${a + 1}`, () => sw.removeAxis(this.study, a)); },
    link(target) { this.editors.linkTarget(target); },
    handleKey(a, event) {
      const axis = this.axes[a];
      if (this.rowDrag.key(a, event)) this.$nextTick(() => { const el = this.$el.querySelector(`[data-axis-id="${this.idOf(axis)}"] .phandle`); if (el) el.focus(); });
    },
    startDrag(a, event) { this.rowDrag.start(a, event); },
  },
  template: `<div class="sweep-editor" role="group" aria-label="Sweep">
      <div v-if="!axes.length" class="sweep-empty">Choose an axis in a parameter's axis cell to sweep it.</div>
      <div v-for="(axis, a) in axes" :key="idOf(axis)" class="saxis" :data-axis-id="idOf(axis)"
           :class="{ off: !enabled(axis), dragged: drag && drag.active && drag.from === a }">
        <div class="saxis-head">
          <button type="button" class="phandle" title="Drag to reorder" :aria-label="'Move axis ' + (a + 1)"
                  @pointerdown="startDrag(a, $event)" @keydown="handleKey(a, $event)"><Icon name="drag_indicator"/></button>
          <button type="button" class="saxis-on" role="checkbox" :aria-checked="enabled(axis) ? 'true' : 'false'" :aria-label="'Enable axis ' + (a + 1)"
                  :title="enabled(axis) ? 'Turn this axis off (its settings stay at their values)' : 'Turn this axis on'"
                  @click="toggleEnabled(axis)"><Icon :name="enabled(axis) ? 'check_box' : 'check_box_outline_blank'"/></button>
          <span class="saxis-num">{{ a + 1 }}</span>
          <template v-if="axis.targets.length === 1">
            <span class="saxis-label">
              <input :value="axis.targets[0].label || ''" placeholder="label" :aria-label="'Label of ' + columnName(axis.targets[0])"
                     title="Display label (the column name is used in files)" @change="setLabel(axis.targets[0], $event)">
            </span>
            <span class="saxis-col" :class="{ warn: !!clash(a, 0) || !!unlinkedAt(a, 0) }" :title="nameTitle(a, 0, axis.targets[0])">
              <span class="saxis-coltext">{{ columnName(axis.targets[0]) }}</span>
              <button v-if="unlinkedAt(a, 0)" type="button" class="link-target" title="Add parameter" aria-label="Add parameter"
                      @click="link(axis.targets[0])"><Icon name="add_circle"/></button>
            </span>
          </template>
          <span v-else class="saxis-zip" :title="zipTitle(axis)">{{ zipLabel(axis) }}</span>
          <button type="button" class="saxis-remove" :title="'Remove axis ' + (a + 1)" :aria-label="'Remove axis ' + (a + 1)" @click="removeAxis(a)"><Icon name="delete"/></button>
        </div>
        <div v-if="axis.targets.length === 1" class="saxis-edit">
          <select class="saxis-mode" :value="mode(axis)" :aria-label="'Values of axis ' + (a + 1)" @change="setMode(axis, $event)">
            <option v-for="[m, text] in MODES()" :key="m" :value="m">{{ text }}</option>
          </select>
          <span v-if="mode(axis) === 'list'" class="slist" :class="{ warn: listBad(axis) }">
            <ExprInput :value="listText(axis)" placeholder="values, separated by commas" :aria-label="'Values of ' + columnName(axis.targets[0])"
                   title="Values, separated by commas (SPICE numbers such as 10k are fine)" @change="setList(axis, $event)" />
          </span>
          <template v-else>
            <span v-for="key in (mode(axis) === 'step' ? ['start', 'stop', 'step'] : ['start', 'stop', 'num'])" :key="key"
                  class="srange" :class="{ snum: key === 'num', warn: rangeBad(axis, key) }">
              <input :value="rangeValue(axis, key)" :placeholder="key" :aria-label="key"
                     :title="key === 'num' ? 'num: how many values, a whole number of at least 2' : key" @change="setRange(axis, key, $event)">
            </span>
          </template>
        </div>
        <div v-if="axis.targets.length > 1" class="saxis-zrow">
          <button type="button" class="saxis-fold" :aria-expanded="isOpen(axis) ? 'true' : 'false'"
                  :title="(isOpen(axis) ? 'Fold' : 'Edit') + ' axis ' + (a + 1)" :aria-label="(isOpen(axis) ? 'Fold' : 'Edit') + ' axis ' + (a + 1)"
                  @click="toggleOpen(axis)"><Icon :name="isOpen(axis) ? 'collapse_content' : 'expand_content'"/></button>
          <span v-if="!isOpen(axis)" class="saxis-summary" :title="summary(axis)">{{ summary(axis) }}</span>
          <div v-else class="svalues">
          <div class="svrow svhead">
            <span v-for="(target, t) in axis.targets" :key="t" class="svcell svtarget" :class="{ warn: !!clash(a, t) || !!unlinkedAt(a, t) }">
              <input :value="target.label || ''" placeholder="label" :aria-label="'Label of ' + columnName(target)"
                     title="Display label (the column name is used in files)" @change="setLabel(target, $event)">
              <span class="svcol" :title="nameTitle(a, t, target)">{{ columnName(target) }}</span>
              <button v-if="unlinkedAt(a, t)" type="button" class="link-target" title="Add parameter" aria-label="Add parameter" @click="link(target)"><Icon name="add_circle"/></button>
            </span>
            <span class="svremove"></span>
          </div>
          <div v-for="(row, r) in rows(axis)" :key="r" class="svrow">
            <span v-for="(item, t) in row" :key="t" class="svcell" :class="{ warn: shown(item).trim() === '' }">
              <ExprInput :value="shown(item)" :aria-label="'Value ' + (r + 1) + ' of ' + columnName(axis.targets[t] || axis.targets[0])" @change="setItem(axis, r, t, $event)" />
            </span>
            <span class="svremove"><button type="button" :title="'Remove row ' + (r + 1)" :aria-label="'Remove row ' + (r + 1)" @click="removeRow(axis, r)"><Icon name="remove"/></button></span>
          </div>
          <div class="svrow svadd">
            <span class="svcell"><button type="button" class="svadd-point" @click="addPoint(axis)">+ point</button></span>
            <span class="svremove"></span>
          </div>
          </div>
        </div>
      </div>
      <div v-if="drag && drag.active && drag.to !== null" class="drop-bar" :style="{ top: drag.barY + 'px' }"></div>
    </div>`,
};
