import { createApp, ref, reactive, computed, onMounted, watch } from "./vendor/vue.esm-browser.prod.js";

async function api(method, url, body) {
  const options = { method, headers: {} };
  if (body !== undefined) {
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(body);
  }
  const response = await fetch(url, options);
  let data = null;
  try { data = await response.json(); } catch { /* non-JSON body */ }
  if (!response.ok) {
    const error = new Error((data && (data.error || JSON.stringify(data.detail))) || `${response.status} ${response.statusText}`);
    error.status = response.status;
    throw error;
  }
  return data;
}

const query = (path) => `?path=${encodeURIComponent(path)}`;
const formatVolts = (value) => (typeof value === "number" ? String(Number(value.toPrecision(6))) : String(value));
const STATUS_ICON = { idle: "", running: "…", ok: "✓", error: "✗" };

// Text input with a suggestion list anchored directly beneath it. Any text is accepted; the
// list only offers `options` that match what was typed. Emits `commit` with the chosen or typed
// text (Enter, picking an item, and blur when `commitOnBlur`).
const Combo = {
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

const App = {
  components: { Combo },
  template: `
  <div class="topbar">
    <span class="title">kicadspice</span>
    <select v-model="selectedPath" @change="openProject" aria-label="Project">
      <option value="" disabled>Select a project&hellip;</option>
      <option v-for="p in projects" :key="p.path" :value="p.path">{{ p.path }}{{ p.has_config ? "" : " (no config)" }}</option>
    </select>
    <button v-if="current && !current.has_config" class="primary" @click="createConfig">Create config</button>
    <button @click="refreshProjects" title="Rescan the project root">Refresh</button>
    <span class="spacer"></span>
    <span v-if="dirty" class="dirty">unsaved changes</span>
    <button class="primary" :disabled="!config || !dirty" @click="save()">Save</button>
  </div>
  <div v-if="conflict" class="banner error">
    <span>The config changed on disk since it was loaded.</span>
    <button @click="reload">Reload</button>
    <button @click="save(true)">Overwrite</button>
  </div>
  <div v-if="message" class="banner" :class="messageKind">
    <span style="white-space: pre-wrap">{{ message }}</span>
    <span class="spacer"></span>
    <button @click="message = ''">Dismiss</button>
  </div>
  <div v-if="netlist && !netlist.available" class="banner info">
    No netlist yet ({{ netlist.reason }}). Probes and refs are free text until it is exported.
  </div>
  <div class="layout" v-if="config">
    <aside class="left" :style="{ width: leftWidth + 'px' }">
      <div class="panel-head">Studies</div>
      <div class="actions">
        <button @click="addStudy">+ Add</button>
        <button :disabled="running || !checkedRunnable.length" @click="runStudies(checkedRunnable)">Run selected</button>
        <button :disabled="running || !runnable.length" @click="runStudies(runnable)">Run all</button>
      </div>
      <ul class="studies">
        <li v-for="s in config.studies" :key="s.id" class="study" :class="{ selected: s.id === selectedId }" @click="selectedId = s.id">
          <input type="checkbox" :disabled="s.type !== 'op'" :checked="checked.has(s.id)" @click.stop @change="toggleChecked(s.id)" :aria-label="'Select ' + s.id">
          <span class="status" :class="statusOf(s.id)" :title="statusOf(s.id)">{{ STATUS_ICON[statusOf(s.id)] }}</span>
          <span class="label">{{ s.name || s.id }}<small>{{ s.id }}</small></span>
          <span v-if="s.type !== 'op'" class="badge">{{ s.type }}</span>
          <button v-else class="run-one" :disabled="running" @click.stop="runStudies([s.id])" :title="'Run ' + s.id">&#9654;</button>
          <button class="delete-one" :disabled="running" @click.stop="deleteStudy(s)" :title="'Delete ' + s.id" :aria-label="'Delete ' + s.id">&times;</button>
        </li>
      </ul>
    </aside>
    <div class="splitter" :class="{ drag: dragging }" @mousedown.prevent="startDrag"></div>
    <main class="middle">
      <template v-if="study">
        <div class="field"><label>Type</label><span class="badge">{{ study.type }}</span>
          <span v-if="!editable" class="muted">Read-only: only op studies can be edited or run here.</span></div>
        <template v-if="editable">
          <div class="field"><label for="f-id">ID</label>
            <input id="f-id" class="grow" :value="study.id" @change="renameStudy(study, $event.target.value)"></div>
          <div class="field"><label for="f-name">Name</label>
            <input id="f-name" class="grow" v-model="study.name"></div>

          <h3>Probes</h3>
          <div class="chips">
            <span v-for="(probe, i) in study.probes" :key="i" class="chip">{{ probe }}
              <button @click="study.probes.splice(i, 1)" :aria-label="'Remove ' + probe">&times;</button></span>
            <Combo v-model="newProbe" :options="probeOptions" placeholder="add net&hellip;" label="add probe" commit-on-blur @commit="addProbe" />
          </div>

          <h3>Parameters</h3>
          <div v-for="(p, i) in study.parameters || []" :key="i" class="param">
            <div class="row">
              <Combo v-model="p.ref" :options="refOptions(i)" placeholder="ref (e.g. R1)" label="ref" />
              <input v-if="showValue(p)" :value="p.value ?? ''" @input="setValue(p, $event.target.value)" placeholder="value (e.g. 47k)" aria-label="value"
                :class="{ warn: isSource(p.ref) }" :title="isSource(p.ref) ? 'V and I elements are set with DC/AC; clear this to remove it.' : ''">
              <template v-if="showSource(p)">
                <label v-for="k in ['dc', 'ac']" :key="k" class="src" :class="{ warn: !isSource(p.ref) }"
                  :title="isSource(p.ref) ? '' : 'Only V and I elements take DC/AC; netlistmod will reject this. Clear it to remove.'">
                  {{ k.toUpperCase() }}
                  <input :value="sourceValue(p, k)" @input="setSource(p, k, $event.target.value)" :placeholder="k.toUpperCase()" :aria-label="k.toUpperCase()">
                </label>
              </template>
              <button @click="addParam(p)" :disabled="p.params && '' in p.params">+ param</button>
              <span class="spacer"></span>
              <button @click="study.parameters.splice(i, 1)">Remove</button>
            </div>
            <div class="row kv" v-for="(setting, name) in p.params || {}" :key="name">
              <input :value="name" @change="renameParam(p, name, $event.target.value)" placeholder="name" aria-label="param name">
              <span>=</span>
              <input :value="setting" @input="p.params[name] = $event.target.value" placeholder="setting" aria-label="param setting">
              <button @click="removeParam(p, name)">&times;</button>
            </div>
          </div>
          <button @click="addParameter">+ Add parameter</button>

          <h3>Test harness sources</h3>
          <div v-for="(s, i) in study.sources || []" :key="i" class="param">
            <div class="row">
              <input :value="s.name ?? ''" @input="s.name = $event.target.value" placeholder="name" aria-label="source name" class="src-name"
                :class="{ warn: !!nameClash(s) }" :title="nameClash(s) ? 'V' + s.name + ' clashes with netlist element ' + nameClash(s) + '.' : ''">
              <span :class="{ warnwrap: unknownNet(s.nets[0]) }" :title="unknownNet(s.nets[0]) ? 'Net not found in the netlist.' : ''">
                <Combo v-model="s.nets[0]" :options="sourceNets" placeholder="+ net" label="positive net" /></span>
              <span :class="{ warnwrap: unknownNet(s.nets[1]) }" :title="unknownNet(s.nets[1]) ? 'Net not found in the netlist.' : ''">
                <Combo v-model="s.nets[1]" :options="sourceNets" placeholder="&minus; net" label="negative net" /></span>
              <label class="src">DC
                <input :value="dcValue(s)" @input="setDc(s, $event.target.value)" placeholder="e.g. 12 or 450m" aria-label="source DC"></label>
              <span v-if="s.stimulus" class="badge" :title="'Stimulus is preserved but not editable here.'">{{ s.stimulus.type }}</span>
              <span class="spacer"></span>
              <button @click="removeSource(i)" :aria-label="'Remove source ' + s.name">Remove</button>
            </div>
          </div>
          <div class="row">
            <button @click="addSource">+ Add source</button>
            <select v-if="copySources.length" :value="''" @change="startCopy($event)" aria-label="Copy sources from">
              <option value="" disabled selected>Copy sources from&hellip;</option>
              <option v-for="c in copySources" :key="c.id" :value="c.id">{{ c.name || c.id }} ({{ c.sources.length }})</option>
            </select>
          </div>
          <div v-if="copyPrompt" class="banner error copy-prompt">
            <span>{{ copyPrompt.clashes.join(', ') }} already exist{{ copyPrompt.clashes.length === 1 ? 's' : '' }} here.</span>
            <button @click="finishCopy('skip')">Skip</button>
            <button @click="finishCopy('overwrite')">Overwrite</button>
            <button @click="finishCopy('both')">Keep both</button>
            <button @click="copyPrompt = null">Cancel</button>
          </div>
        </template>
        <template v-else-if="study.sources && study.sources.length">
          <h3>Test harness sources</h3>
          <div v-for="(s, i) in study.sources" :key="i" class="muted">
            {{ s.name }}: {{ (s.nets || []).join(' / ') }}<span v-if="'DC' in s">, DC {{ s.DC }}</span><span v-if="s.stimulus">, {{ s.stimulus.type }}</span>
          </div>
        </template>

        <h3>Results</h3>
        <div v-if="result && result.status === 'ok'">
          <table class="results">
            <thead><tr><th>Net</th><th>Voltage (V)</th></tr></thead>
            <tbody>
              <tr v-for="(value, net) in result.probes" :key="net"><td>{{ net }}</td><td class="num">{{ formatVolts(value) }}</td></tr>
              <tr v-if="!Object.keys(result.probes).length"><td colspan="2" class="muted">No probes.</td></tr>
            </tbody>
          </table>
        </div>
        <div v-else-if="result" class="errtext">{{ result.error }}</div>
        <div v-else class="muted">{{ statusOf(study.id) === 'running' ? 'Running…' : 'Not run yet.' }}</div>
      </template>
      <div v-else class="empty">Select a study, or add one.</div>
    </main>
  </div>
  <div v-else class="middle"><div class="empty">Select a project to begin.</div></div>
  `,
  setup() {
    const projects = ref([]);
    const selectedPath = ref("");
    const config = ref(null);
    const version = ref(null);
    const snapshot = ref("");
    const netlist = ref(null);
    const selectedId = ref(null);
    const checked = reactive(new Set());
    const statuses = reactive({});
    const results = reactive({});
    const running = ref(false);
    const conflict = ref(false);
    const message = ref("");
    const messageKind = ref("error");
    const leftWidth = ref(300);
    const dragging = ref(false);
    const newProbe = ref("");
    const copyPrompt = ref(null);

    const current = computed(() => projects.value.find((p) => p.path === selectedPath.value));
    const dirty = computed(() => !!config.value && JSON.stringify(config.value) !== snapshot.value);
    const study = computed(() => (config.value ? config.value.studies.find((s) => s.id === selectedId.value) : null));
    const editable = computed(() => !!study.value && study.value.type === "op");
    const runnable = computed(() => (config.value ? config.value.studies.filter((s) => s.type === "op").map((s) => s.id) : []));
    const checkedRunnable = computed(() => runnable.value.filter((id) => checked.has(id)));
    const nets = computed(() => (netlist.value && netlist.value.available ? netlist.value.nets : []));
    const components = computed(() => (netlist.value && netlist.value.available ? netlist.value.components : []));
    const result = computed(() => (study.value ? results[study.value.id] : null));
    const statusOf = (id) => statuses[id] || "idle";

    const fail = (error) => { message.value = error.message || String(error); messageKind.value = "error"; };
    const clearRun = () => { checked.clear(); for (const k of Object.keys(statuses)) delete statuses[k]; for (const k of Object.keys(results)) delete results[k]; };

    async function refreshProjects() {
      try { projects.value = await api("GET", "/api/projects"); } catch (error) { fail(error); }
    }

    async function loadConfig() {
      const loaded = await api("GET", "/api/projects/config" + query(selectedPath.value));
      config.value = loaded.config;
      if (!Array.isArray(config.value.studies)) config.value.studies = [];
      version.value = loaded.version;
      snapshot.value = JSON.stringify(loaded.config);
      conflict.value = false;
      selectedId.value = config.value.studies.length ? config.value.studies[0].id : null;
      clearRun();
      try { netlist.value = await api("GET", "/api/projects/netlist" + query(selectedPath.value)); }
      catch (error) { netlist.value = { available: false, reason: error.message }; }
    }

    let confirmedPath = "";
    async function openProject() {
      if (dirty.value && !confirm("Discard unsaved changes?")) { selectedPath.value = confirmedPath; return; }
      confirmedPath = selectedPath.value;
      config.value = null; netlist.value = null; message.value = ""; conflict.value = false;
      if (current.value && current.value.has_config) {
        try { await loadConfig(); } catch (error) { fail(error); }
      }
    }

    async function createConfig() {
      try {
        await api("POST", "/api/projects", { path: selectedPath.value });
        await refreshProjects();
        await loadConfig();
      } catch (error) { fail(error); }
    }

    async function reload() {
      try { await loadConfig(); message.value = ""; } catch (error) { fail(error); }
    }

    async function save(overwrite = false) {
      try {
        const saved = await api("PUT", "/api/projects/config" + query(selectedPath.value),
          { config: config.value, version: version.value, overwrite });
        version.value = saved.version;
        snapshot.value = JSON.stringify(config.value);
        conflict.value = false;
        message.value = "";
        return true;
      } catch (error) {
        if (error.status === 409) conflict.value = true; else fail(error);
        return false;
      }
    }

    function uniqueId() {
      const taken = new Set(config.value.studies.map((s) => s.id));
      let n = config.value.studies.length + 1;
      while (taken.has(`study${n}`)) n++;
      return `study${n}`;
    }
    function addStudy() {
      const id = uniqueId();
      config.value.studies.push({ id, name: "New study", type: "op", probes: [] });
      selectedId.value = id;
    }
    function moveKey(map, from, to) {
      if (from in map) { map[to] = map[from]; delete map[from]; }
    }
    function renameStudy(target, newId) {
      newId = newId.trim();
      const old = target.id;
      if (!newId || newId === old) return;
      if (config.value.studies.some((s) => s !== target && s.id === newId)) { fail(new Error(`Duplicate study id '${newId}'.`)); return; }
      target.id = newId;
      moveKey(statuses, old, newId); moveKey(results, old, newId);
      if (checked.delete(old)) checked.add(newId);
      if (selectedId.value === old) selectedId.value = newId;
    }
    function deleteStudy(target) {
      if (!confirm(`Delete study '${target.id}'?`)) return;
      const index = config.value.studies.indexOf(target);
      config.value.studies.splice(index, 1);
      checked.delete(target.id); delete statuses[target.id]; delete results[target.id];
      if (selectedId.value === target.id) {
        const next = config.value.studies[Math.min(index, config.value.studies.length - 1)];
        selectedId.value = next ? next.id : null;
      }
    }
    function toggleChecked(id) { if (!checked.delete(id)) checked.add(id); }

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

    // --- harness sources (op studies) ---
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

    async function runStudies(ids) {
      if (running.value || !ids.length) return;
      running.value = true;
      try {
        if (dirty.value && !(await save())) return;
        for (const id of ids) {
          statuses[id] = "running"; delete results[id];
          try {
            const outcome = await api("POST", "/api/projects/run", { path: selectedPath.value, study_id: id });
            results[id] = outcome;
            statuses[id] = outcome.status === "ok" ? "ok" : "error";
          } catch (error) {
            results[id] = { id, status: "error", error: error.message };
            statuses[id] = "error";
          }
        }
      } finally { running.value = false; }
    }

    let startX = 0, startWidth = 0;
    function onMove(event) { leftWidth.value = Math.max(160, startWidth + event.clientX - startX); }
    function onUp() { dragging.value = false; window.removeEventListener("mousemove", onMove); window.removeEventListener("mouseup", onUp); }
    function startDrag(event) {
      startX = event.clientX; startWidth = leftWidth.value; dragging.value = true;
      window.addEventListener("mousemove", onMove); window.addEventListener("mouseup", onUp);
    }

    watch(selectedId, () => { copyPrompt.value = null; });
    onMounted(refreshProjects);
    window.addEventListener("beforeunload", (event) => { if (dirty.value) { event.preventDefault(); event.returnValue = ""; } });

    return {
      projects, selectedPath, config, netlist, selectedId, checked, running, conflict, message, messageKind, leftWidth, dragging, newProbe, copyPrompt, copySources,
      current, dirty, study, editable, runnable, checkedRunnable, probeOptions, refOptions, result, statusOf, STATUS_ICON, formatVolts,
      refreshProjects, openProject, createConfig, reload, save, addStudy, renameStudy, deleteStudy, toggleChecked,
      addProbe, addParameter, setValue, isSource, showSource, showValue, sourceValue, setSource, addParam, renameParam, removeParam, runStudies, startDrag,
      dcValue, setDc, sourceNets, unknownNet, nameClash, addSource, removeSource, startCopy, finishCopy,
    };
  },
};

createApp(App).mount("#app");
