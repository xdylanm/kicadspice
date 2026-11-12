// Study editors: the suggestion combo box and the editing logic for probes, parameters and
// test-harness sources. The markup lives in the App template; this module holds the behaviour.
import { computed } from "./vendor/vue.esm-browser.prod.js";

// Text input with a suggestion list anchored directly beneath it. Any text is accepted; the
// list only offers `options` that match what was typed. Emits `commit` with the chosen or typed
// text (Enter, picking an item, and blur when `commitOnBlur`).
export const Combo = {
  props: { modelValue: { type: String, default: "" }, options: { type: Array, default: () => [] }, placeholder: String, label: String, commitOnBlur: Boolean },
  emits: ["update:modelValue", "commit"],
  data() { return { open: false, typed: false, active: -1 }; },
  computed: {
    // Until the user types, show every option (so a filled field can be re-picked).
    filtered() {
      const needle = this.typed ? this.modelValue.trim().toLowerCase() : "";
      return this.options.filter((option) => option.toLowerCase().includes(needle));
    },
  },
  methods: {
    onInput(event) { this.typed = true; this.active = -1; this.open = true; this.$emit("update:modelValue", event.target.value); },
    onFocus() { this.typed = false; this.open = true; },
    onBlur() { this.open = false; if (this.commitOnBlur && this.modelValue.trim()) this.$emit("commit", this.modelValue.trim()); },
    pick(option) { this.open = false; this.typed = false; this.active = -1; this.$emit("update:modelValue", option); this.$emit("commit", option); },
    onKey(event) {
      const count = this.filtered.length;
      if (event.key === "ArrowDown" || event.key === "ArrowUp") {
        event.preventDefault();
        if (!count) return;
        this.open = true;
        const step = event.key === "ArrowDown" ? 1 : -1;
        this.active = (this.active + step + count) % count;
      } else if (event.key === "Enter") {
        event.preventDefault();
        if (this.open && this.active >= 0 && this.filtered[this.active] !== undefined) this.pick(this.filtered[this.active]);
        else { this.open = false; if (this.modelValue.trim()) this.$emit("commit", this.modelValue.trim()); }
      } else if (event.key === "Escape") { this.open = false; }
    },
  },
  template: `
    <span class="combo">
      <input :value="modelValue" :placeholder="placeholder" :aria-label="label" autocomplete="off" role="combobox"
             :aria-expanded="open && filtered.length > 0" @input="onInput" @focus="onFocus" @blur="onBlur" @keydown="onKey">
      <ul v-if="open && filtered.length" class="combo-list" role="listbox">
        <li v-for="(option, i) in filtered" :key="option" role="option" :class="{ active: i === active }"
            @mousedown.prevent="pick(option)" @mousemove="active = i">{{ option }}</li>
      </ul>
    </span>`,
};

// Editing behaviour for the selected study. `config`, `study`, `netlist`, `newProbe` and
// `copyPrompt` are refs owned by the App.
export function useStudyEditors({ config, study, netlist, newProbe, copyPrompt }) {
  const nets = computed(() => (netlist.value && netlist.value.available ? netlist.value.nets : []));
  const components = computed(() => (netlist.value && netlist.value.available ? netlist.value.components : []));

  const sameName = (a, b) => a.toLowerCase() === b.toLowerCase(); // SPICE names are case-insensitive
  // Suggestions exclude what is already used: a probe once, a component ref once.
  const probeOptions = computed(() => (study.value ? nets.value.filter((n) => !study.value.probes.some((p) => sameName(p, n))) : []));
  function refOptions(index) {
    const used = (study.value.parameters || []).filter((_, i) => i !== index).map((p) => p.ref || "");
    return components.value.filter((c) => !used.some((u) => sameName(u, c)));
  }

  function addProbe(text) {
    const probe = (typeof text === "string" ? text : newProbe.value).trim();
    if (probe && !study.value.probes.some((p) => sameName(p, probe))) study.value.probes.push(probe);
    newProbe.value = "";
  }
  function addParameter() {
    if (!study.value.parameters) study.value.parameters = [];
    study.value.parameters.push({ ref: "" });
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
  const copySources = computed(() => (config.value && study.value
    ? config.value.studies.filter((s) => s !== study.value && Array.isArray(s.sources) && s.sources.length) : []));
  function startCopy(event) {
    const from = config.value.studies.find((s) => s.id === event.target.value);
    event.target.value = "";
    if (!from) return;
    const incoming = JSON.parse(JSON.stringify(from.sources));
    const have = new Set((study.value.sources || []).map((s) => s.name));
    const clashes = incoming.filter((s) => have.has(s.name)).map((s) => s.name);
    if (!clashes.length) mergeSources(incoming, "both"); else copyPrompt.value = { incoming, clashes };
  }
  function finishCopy(mode) {
    const { incoming } = copyPrompt.value;
    copyPrompt.value = null;
    mergeSources(incoming, mode);
  }
  function mergeSources(incoming, mode) {
    if (!study.value.sources) study.value.sources = [];
    const list = study.value.sources;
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
    if (!list.length) delete study.value.sources;
  }

  return {
    probeOptions, refOptions, addProbe, addParameter, setValue, isSource, showSource, showValue, sourceValue, setSource,
    addParam, renameParam, removeParam, analysisValue, setAnalysis, setUic, dcValue, setDc, sourceNets, unknownNet, nameClash, addSource, removeSource,
    copySources, startCopy, finishCopy,
  };
}
