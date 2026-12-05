import { createApp, ref, reactive, computed, onMounted, watch, nextTick } from "./vendor/vue.esm-browser.prod.js";
import { Icon } from "./icons.js";
import { Combo, CopyFrom, CopyPrompt, ConfigSection, useStudyEditors, useSimulatorEditor, missingName, missingSetting, withoutBlankParameters,
  analysisSummary, probesSummary, parametersSummary, sourcesSummary } from "./editors.js";
import { StimulusSparkline, StimulusPreview } from "./stimulus.js";
import { loadJSON, saveJSON } from "./storage.js";
import { PROBE_KINDS, probeItems, probeLabel, probesOf } from "./probes.js";
import { Workspace, STATUS_ICON, RUNNABLE_TYPES, emptyLayout, parseLayout, syncTabs, activeTabOf, showTab, findTile, addTile, hasWaveformTiles, addWaveformTiles } from "./workspace.js";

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

// Side panels: default and minimum widths (px). Widths and collapsed states are remembered per browser.
const PANELS_KEY = "kicadspice:panels";
// Config panel sections the user collapsed, remembered per browser (not per study or project).
const SECTIONS_KEY = "kicadspice:sections";
const SECTION_IDS = ["analysis", "probes", "parameters", "sources"];
function loadCollapsedSections() {
  const stored = loadJSON(SECTIONS_KEY, []);
  return Array.isArray(stored) ? stored.filter((id) => SECTION_IDS.includes(id)) : [];
}
const PANEL_DEFAULTS = { list: { width: 300, min: 160 }, config: { width: 380, min: 280 } };
function loadPanels() {
  const stored = loadJSON(PANELS_KEY, {}) || {};
  const panels = {};
  for (const [name, { width, min }] of Object.entries(PANEL_DEFAULTS)) {
    const saved = stored[name] || {};
    panels[name] = {
      width: typeof saved.width === "number" && Number.isFinite(saved.width) ? Math.max(min, saved.width) : width,
      collapsed: saved.collapsed === true,
    };
  }
  return panels;
}
// Study types the config panel edits (the UI runs RUNNABLE_TYPES).
const EDITABLE_TYPES = ["op", "tran", "ac"];
const isRunnable = (study) => RUNNABLE_TYPES.includes(study.type);
// What the UI calls a study: its name. The id is internal and never shown.
const studyName = (study) => study.name || "Untitled";

// A new study's id: 8 random characters from 0-9a-z, drawn again if the config already has it.
const ID_CHARS = "0123456789abcdefghijklmnopqrstuvwxyz";
function newStudyId(taken) {
  for (;;) {
    const id = Array.from(crypto.getRandomValues(new Uint8Array(8)), (b) => ID_CHARS[b % ID_CHARS.length]).join("");
    if (!taken.has(id)) return id;
  }
}
const NEW_TRAN_ANALYSIS = { tstep: "1u", tstop: "1m" };
const NEW_AC_ANALYSIS = { variation: "dec", points: 20, fstart: "10", fstop: "1Meg" };
const WAVEFORM_TYPES = ["tran", "ac"];
const workspaceKey = (root, project) => `kicadspice:workspace:${root}:${project}`;

const App = {
  components: { Icon, Combo, CopyFrom, CopyPrompt, ConfigSection, Workspace, StimulusSparkline, StimulusPreview },
  template: `
  <div class="topbar">
    <span class="title">kicadspice</span>
    <select v-model="selectedPath" @change="openProject" aria-label="Project">
      <option value="" disabled>Select a project&hellip;</option>
      <option v-for="p in projects" :key="p.path" :value="p.path">{{ p.path }}{{ p.has_config ? "" : " (no config)" }}</option>
    </select>
    <button v-if="current && !current.has_config" class="primary" @click="createConfig">Create config</button>
    <button @click="refreshProjects" title="Rescan the project root">Refresh</button>
    <button v-if="current" class="export" :class="{ attention: needsExport }" :disabled="!cliAvailable || exporting" @click="exportNetlist"
      :title="exportTitle">{{ exporting ? "Exporting\u2026" : "Export netlist" }}</button>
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
  <div v-if="needsExport" class="banner error netlist-status">
    <span v-if="netlistStatus.status === 'missing'">No netlist yet. Probes and refs are free text until it is exported.</span>
    <span v-else>The schematic was saved after the netlist was exported, so studies would run on the old circuit.</span>
    <span v-if="!cliAvailable">Export it from KiCad (Export &rsaquo; Netlist &rsaquo; SPICE): {{ netlistStatus.kicad_cli.reason }}</span>
    <span class="spacer"></span>
    <button v-if="cliAvailable" class="primary" :disabled="exporting" @click="exportNetlist">{{ exporting ? "Exporting\u2026" : "Export netlist" }}</button>
  </div>
  <div v-else-if="netlist && !netlist.available" class="banner info">
    The netlist can't be read ({{ netlist.reason }}). Probes and refs are free text.
  </div>
  <div class="layout" v-if="config">
    <button v-if="panels.list.collapsed" class="rail" @click="panels.list.collapsed = false" title="Show studies" aria-label="Show studies">
      <span><Icon name="left_panel_open"/></span><span class="rail-label">Studies</span></button>
    <template v-else>
    <aside class="left" :style="{ width: panels.list.width + 'px' }">
      <div class="panel-head">Studies<span class="spacer"></span>
        <button class="collapse" @click="panels.list.collapsed = true" title="Hide studies" aria-label="Hide studies"><Icon name="left_panel_close"/></button></div>
      <div class="actions">
        <select :value="''" @change="addStudyFrom($event)" aria-label="Add study">
          <option value="" disabled selected>+ Add study&hellip;</option>
          <option v-for="t in EDITABLE_TYPES" :key="t" :value="t">{{ t }}</option>
        </select>
        <button :disabled="running || !checkedRunnable.length" @click="runStudies(checkedRunnable)">Run selected</button>
        <button :disabled="running || !runnable.length" @click="runStudies(runnable)">Run all</button>
      </div>
      <ul class="studies">
        <li v-for="s in config.studies" :key="s.id" class="study" :class="{ selected: s.id === selectedId }" @click="selectedId = s.id">
          <input type="checkbox" :disabled="!isRunnable(s)" :checked="checked.has(s.id)" @click.stop @change="toggleChecked(s.id)" :aria-label="'Select ' + studyName(s)">
          <span class="status" :class="statusOf(s.id)" :title="statusOf(s.id)"><Icon v-if="STATUS_ICON[statusOf(s.id)]" :name="STATUS_ICON[statusOf(s.id)]"/></span>
          <span class="label">{{ studyName(s) }}</span>
          <span class="badge">{{ s.type }}</span>
          <button v-if="isRunnable(s)" class="run-one" :disabled="running" @click.stop="runStudies([s.id])" :title="'Run ' + studyName(s)" :aria-label="'Run ' + studyName(s)"><Icon name="play_circle"/></button>
          <button class="delete-one" :disabled="running" @click.stop="deleteStudy(s)" :title="'Delete ' + studyName(s)" :aria-label="'Delete ' + studyName(s)"><Icon name="delete"/></button>
        </li>
      </ul>
      <div class="settings-foot">
        <div v-if="settingsOpen" class="settings-body" id="settings-body">
          <p class="muted note">These apply to every study in this config. Runs use only these settings: .spiceinit files on this machine are not read.</p>
          <div class="field"><label for="f-compat">Compatibility</label>
            <select id="f-compat" class="grow" :value="compat().dialect" @change="setCompatibility($event.target.value, compat().whole)">
              <option value="">None</option>
              <option v-for="d in simulatorChoices.dialects || []" :key="d.flag" :value="d.flag">{{ d.label }} ({{ d.flag }})</option>
              <option v-if="compat().dialect === 'custom'" value="custom">custom: {{ config.simulator.compatibility }}</option>
            </select></div>
          <label class="check"><input type="checkbox" :checked="compat().whole" :disabled="compat().dialect === 'custom'"
            @change="setCompatibility(compat().dialect, $event.target.checked)"> Whole netlist ({{ simulatorChoices.whole || 'a' }})</label>
          <h3>Solver options</h3>
          <p class="muted note">Added to the simulated netlist as one .options line, e.g. reltol = 1e-4. Leave the value blank for an option without one (klu).</p>
          <!-- keyed by position: a rename keeps the row (and focus) instead of rebuilding it -->
          <div class="row kv" v-for="(value, name, i) in options()" :key="i">
            <input :value="name" @change="renameOption(name, $event.target.value)" placeholder="name" aria-label="option name">
            <span>=</span>
            <input :value="optionText(value)" @input="setOption(name, $event.target.value)" placeholder="no value" aria-label="option value">
            <button @click="removeOption(name)" :aria-label="'Remove option ' + name" title="Remove option"><Icon name="delete"/></button>
          </div>
          <button @click="addOption" :disabled="'' in options()">+ Add option</button>
        </div>
        <button class="settings-head" :class="{ open: settingsOpen }" :aria-expanded="settingsOpen" aria-controls="settings-body" @click="settingsOpen = !settingsOpen">
          <span class="gear" aria-hidden="true"><Icon name="settings"/></span>
          <span class="label">Simulator settings<small>{{ simulatorSummary() }}</small></span>
          <span class="chevron" aria-hidden="true"><Icon :name="settingsOpen ? 'bottom_panel_close' : 'bottom_panel_open'"/></span>
        </button>
      </div>
    </aside>
    <div class="splitter" :class="{ drag: dragging === 'list' }" @mousedown.prevent="startDrag('list', $event)"></div>
    </template>

    <button v-if="panels.config.collapsed" class="rail" @click="panels.config.collapsed = false" title="Show config" aria-label="Show config">
      <span><Icon name="left_panel_open"/></span><span class="rail-label">Config</span></button>
    <template v-else>
    <aside class="config" :style="{ width: panels.config.width + 'px' }">
      <div class="panel-head">Config<span class="spacer"></span>
        <button class="collapse" @click="panels.config.collapsed = true" title="Hide config" aria-label="Hide config"><Icon name="left_panel_close"/></button></div>
      <div class="config-body">
      <template v-if="study">
        <div class="field"><label>Type</label><span class="badge">{{ study.type }}</span></div>
        <div v-if="!editable" class="muted note">Read-only: only op, tran and ac studies can be edited here.</div>
        <template v-if="editable">
          <div class="field"><label for="f-name">Name</label>
            <input id="f-name" class="grow" v-model="study.name"></div>
          <div class="field desc-field"><label for="f-desc">Description</label>
            <textarea v-if="editingDescription" id="f-desc" ref="descBox" class="grow desc-edit" rows="3" v-model="descriptionDraft"
              @blur="commitDescription" @keydown.esc.prevent="cancelDescription"></textarea>
            <div v-else id="f-desc" class="grow desc-text" role="button" tabindex="0" @click="openDescription"
              @keydown.enter.prevent="openDescription" @keydown.space.prevent="openDescription">
              <template v-if="study.description">{{ study.description }} <span class="hint">(click to edit)</span></template>
              <span v-else class="hint">Add a description...</span></div></div>

          <ConfigSection v-if="study.type === 'tran' || study.type === 'ac'" id="analysis" title="Analysis" :summary="analysisSummary(study)"
            :collapsed="collapsedSections.has('analysis')" @toggle="toggleSection">
            <div v-if="study.type === 'tran'" class="analysis">
              <label v-for="k in ['tstep', 'tstop', 'tstart']" :key="k" class="src"><span>{{ k }}</span>
                <input :value="analysisValue(study, k)" @input="setAnalysis(study, k, $event.target.value)"
                  :placeholder="k === 'tstart' ? 'optional' : 'e.g. 1u'" :aria-label="k"></label>
              <label class="src uic"><input type="checkbox" :checked="study.analysis && study.analysis.uic === true"
                @change="setUic(study, $event.target.checked)" aria-label="uic"> UIC</label>
            </div>
            <div v-else class="analysis">
              <label class="src"><span>sweep</span>
                <select :value="(study.analysis || {}).variation || ''" @change="setAnalysis(study, 'variation', $event.target.value)" aria-label="variation">
                  <option value="dec">Decade</option><option value="oct">Octave</option><option value="lin">Linear</option>
                </select></label>
              <label class="src points"><span>{{ pointsLabel(study) }}</span>
                <input :value="analysisValue(study, 'points')" @input="setPoints(study, $event.target.value)" placeholder="e.g. 20" :aria-label="pointsLabel(study)"></label>
              <label v-for="k in ['fstart', 'fstop']" :key="k" class="src"><span>{{ k }}</span>
                <input :value="analysisValue(study, k)" @input="setAnalysis(study, k, $event.target.value)"
                  :placeholder="k === 'fstart' ? 'e.g. 10' : 'e.g. 1Meg'" :aria-label="k"></label>
            </div>
          </ConfigSection>

          <ConfigSection id="probes" title="Probes" :summary="probesSummary(study)" :collapsed="collapsedSections.has('probes')" @toggle="toggleSection">
            <template #actions><CopyFrom label="Copy probes from" :candidates="probeCopyCandidates" @pick="copyInto('probes', copyProbes, $event)" /></template>
          <h4>Voltage</h4>
          <div class="chips">
            <span v-for="(probe, i) in probesOf(study, 'voltage')" :key="i" class="chip">{{ probe }}
              <button @click="removeProbe('voltage', i)" :aria-label="'Remove ' + probe"><Icon name="close"/></button></span>
            <Combo v-model="newProbe" :options="probeOptions" placeholder="add net&hellip;" label="add voltage probe" commit-on-blur @commit="addProbe($event, 'voltage')" />
          </div>
          <h4>Current</h4>
          <div class="chips">
            <span v-for="(probe, i) in probesOf(study, 'current')" :key="i" class="chip" :title="probeLabel(probe, 'current')">{{ probe }}
              <button @click="removeProbe('current', i)" :aria-label="'Remove current probe ' + probe"><Icon name="close"/></button></span>
            <Combo v-model="newCurrent" :options="currentOptions" placeholder="add element&hellip;" label="add current probe" commit-on-blur @commit="addProbe($event, 'current')" />
          </div>
          </ConfigSection>

          <ConfigSection id="parameters" title="Parameters" :summary="parametersSummary(study)" :collapsed="collapsedSections.has('parameters')" @toggle="toggleSection">
            <template #actions><CopyFrom label="Copy parameters from" :candidates="parameterCopyCandidates" @pick="copyInto('parameters', copyParameters, $event)" /></template>
          <div v-for="(p, i) in study.parameters || []" :key="i" class="param">
            <template v-if="isModelEntry(p)">
              <div class="row">
                <Combo v-model="p.model" :options="modelOptions(i)" placeholder="model (e.g. __RV1)" label="model" commit-on-blur @commit="(text, was) => autopopulateEntry(p, text, was)" />
                <button v-if="canReset(p)" class="reset-params" @click="resetEntry(p)" :disabled="resetIsNoop(p)" title="Restore params to netlist values" aria-label="Restore params to netlist values"><Icon name="restore_page"/></button>
                <button @click="study.parameters.splice(i, 1)" title="Remove parameter entry" aria-label="Remove parameter entry"><Icon name="delete"/></button>
                <button @click="addParam(p)" :disabled="p.params && '' in p.params">+ param</button>
              </div>
              <div class="row kv" v-for="(setting, name) in p.params || {}" :key="name">
                <Combo :model-value="name" :options="paramNameOptions(p, name)" placeholder="name" label="param name" commit-on-blur @commit="renameParam(p, name, $event)"
                  :class="{ warn: missingName(name, setting) }" :title="missingName(name, setting) ? NAME_HINT : ''" />
                <span>=</span>
                <input :value="setting" @input="p.params[name] = $event.target.value" placeholder="setting" aria-label="param setting"
                  :class="{ warn: missingSetting(name, setting) }" :title="missingSetting(name, setting) ? SETTING_HINT : ''">
                <button @click="removeParam(p, name)" :title="'Remove param ' + name" :aria-label="'Remove param ' + name"><Icon name="remove"/></button>
              </div>
            </template>
            <template v-else-if="isParamEntry(p)">
              <div class="row">
                <Combo v-model="p.param" :options="paramDefOptions(i)" placeholder=".param name (e.g. R_base)" label=".param name" commit-on-blur @commit="(text, was) => fillParamValue(p, text, was)"
                  :class="{ warn: missingName(p.param, p.value) }" :title="missingName(p.param, p.value) ? NAME_HINT : ''" />
                <input class="value" v-model="p.value" placeholder="value (e.g. 10k or {2*n})" aria-label=".param value"
                  :class="{ warn: missingSetting(p.param, p.value) }" :title="missingSetting(p.param, p.value) ? SETTING_HINT : ''">
                <button v-if="canReset(p)" class="reset-params" @click="resetEntry(p)" :disabled="resetIsNoop(p)" title="Restore value to netlist value" aria-label="Restore value to netlist value"><Icon name="restore_page"/></button>
                <button @click="study.parameters.splice(i, 1)" title="Remove parameter entry" aria-label="Remove parameter entry"><Icon name="delete"/></button>
              </div>
            </template>
            <template v-else>
            <div class="row">
              <Combo v-model="p.ref" :options="refOptions(i)" placeholder="ref (e.g. R1)" label="ref" commit-on-blur @commit="(text, was) => autopopulateEntry(p, text, was)" />
              <button v-if="canReset(p)" class="reset-params" @click="resetEntry(p)" :disabled="resetIsNoop(p)" title="Restore params to netlist values" aria-label="Restore params to netlist values"><Icon name="restore_page"/></button>
              <button @click="study.parameters.splice(i, 1)" title="Remove parameter entry" aria-label="Remove parameter entry"><Icon name="delete"/></button>
            </div>
            <div class="row">
              <input v-if="showValue(p)" class="value" :value="p.value ?? ''" @input="setValue(p, $event.target.value)" placeholder="value (e.g. 47k)" aria-label="value"
                :class="{ warn: isSource(p.ref) }" :title="isSource(p.ref) ? 'V and I elements are set with DC/AC; clear this to remove it.' : ''">
              <template v-if="showSource(p)">
                <label class="src" :class="{ warn: !isSource(p.ref) }"
                  :title="isSource(p.ref) ? '' : 'Only V and I elements take DC/AC; netlistmod will reject this. Clear it to remove.'">
                  DC
                  <input :value="sourceValue(p, 'dc')" @input="setSource(p, 'dc', $event.target.value)" placeholder="DC" aria-label="DC">
                </label>
                <template v-if="partAcKnown(p)">
                  <label class="src" :class="{ warn: !isSource(p.ref) }"
                    :title="isSource(p.ref) ? '' : 'Only V and I elements take DC/AC; netlistmod will reject this. Clear it to remove.'">
                    AC
                    <input :value="partAc(p, 'mag')" @input="setPartAc(p, 'mag', $event.target.value)" placeholder="AC" aria-label="AC">
                  </label>
                  <label class="src" :class="{ warn: !isSource(p.ref) }" title="AC phase in degrees">phase
                    <input :value="partAc(p, 'phase')" @input="setPartAc(p, 'phase', $event.target.value)" :disabled="!partAc(p, 'mag')"
                      placeholder="0" aria-label="AC phase"></label>
                </template>
                <span v-else class="badge warn" title="This AC value is preserved but not editable here.">AC</span>
              </template>
              <button @click="addParam(p)" :disabled="p.params && '' in p.params">+ param</button>
            </div>
            <div class="row kv" v-for="(setting, name) in p.params || {}" :key="name">
              <input :value="name" @change="renameParam(p, name, $event.target.value)" placeholder="name" aria-label="param name"
                :class="{ warn: missingName(name, setting) }" :title="missingName(name, setting) ? NAME_HINT : ''">
              <span>=</span>
              <input :value="setting" @input="p.params[name] = $event.target.value" placeholder="setting" aria-label="param setting"
                :class="{ warn: missingSetting(name, setting) }" :title="missingSetting(name, setting) ? SETTING_HINT : ''">
              <button @click="removeParam(p, name)" :title="'Remove param ' + name" :aria-label="'Remove param ' + name"><Icon name="remove"/></button>
            </div>
            </template>
          </div>
          <button @click="addParameter">+ Add parameter</button>
          <button @click="addModelParameter">+ Add model parameter</button>
          <button @click="addParamEntry">+ Add .param</button>
          <CopyPrompt v-if="copyPrompt && copyPrompt.section === 'parameters'" :prompt="copyPrompt" @close="copyPrompt = null" />
          </ConfigSection>

          <ConfigSection id="sources" title="Test harness sources" :summary="sourcesSummary(study)" :collapsed="collapsedSections.has('sources')" @toggle="toggleSection">
            <template #actions><CopyFrom label="Copy sources from" :candidates="sourceCopyCandidates" @pick="copyInto('sources', copySources, $event)" /></template>
          <div v-for="(s, i) in study.sources || []" :key="i" class="param source" :class="{ open: expandedSource === s }">
            <div class="row">
              <input :value="s.name ?? ''" @input="s.name = $event.target.value" placeholder="name" aria-label="source name" class="src-name"
                :class="{ warn: !!nameClash(s) }" :title="nameClash(s) ? 'V' + s.name + ' clashes with netlist element ' + nameClash(s) + '.' : ''">
              <select v-if="stimulusKnown(s)" class="fn" :value="stimulusType(s)" @change="setFunction(s, $event.target.value); if ($event.target.value) expandedSource = s"
                aria-label="stimulus function">
                <option value="">DC only</option>
                <option v-for="f in stimulusFunctions" :key="f.name" :value="f.name">{{ f.name }}</option>
              </select>
              <span v-else class="badge" :title="'Stimulus type ' + s.stimulus.type + ' is preserved but not editable here.'">{{ s.stimulus.type }}</span>
              <span v-if="s.stimulus && stimulusKnown(s)" class="summary" :title="summaryOf(s, Infinity)">{{ summaryOf(s) }}</span>
              <span v-else class="spacer"></span>
              <button v-if="s.stimulus && stimulusKnown(s)" class="expand" @click="expandedSource = expandedSource === s ? null : s"
                :aria-expanded="expandedSource === s" :aria-label="(expandedSource === s ? 'Collapse ' : 'Edit stimulus of ') + s.name"
                :title="expandedSource === s ? 'Hide stimulus editor' : 'Edit stimulus'"><Icon :name="expandedSource === s ? 'collapse_content' : 'expand_content'"/></button>
              <button class="remove" @click="removeSource(i)" :aria-label="'Remove source ' + s.name" title="Remove source"><Icon name="delete"/></button>
            </div>
            <div class="row">
              <span class="net" :class="{ warnwrap: unknownNet(s.nets[0]) }" :title="unknownNet(s.nets[0]) ? 'Net not found in the netlist.' : ''">
                <Combo v-model="s.nets[0]" :options="sourceNets" placeholder="+ net" label="positive net" /></span>
              <span class="net" :class="{ warnwrap: unknownNet(s.nets[1]) }" :title="unknownNet(s.nets[1]) ? 'Net not found in the netlist.' : ''">
                <Combo v-model="s.nets[1]" :options="sourceNets" placeholder="&minus; net" label="negative net" /></span>
              <label class="src">DC
                <input :value="dcValue(s)" @input="setDc(s, $event.target.value)" placeholder="0" title="DC value, e.g. 12 or 450m" aria-label="source DC"></label>
              <template v-if="sourceAcKnown(s)">
                <label class="src">AC
                  <input :value="sourceAc(s, 'mag')" @input="setSourceAc(s, 'mag', $event.target.value)" placeholder="none"
                    title="AC magnitude for ac studies, e.g. 1" aria-label="source AC"></label>
                <label class="src">phase
                  <input :value="sourceAc(s, 'phase')" @input="setSourceAc(s, 'phase', $event.target.value)" :disabled="!sourceAc(s, 'mag')"
                    placeholder="0" title="AC phase in degrees" aria-label="source AC phase"></label>
              </template>
              <span v-else class="badge warn" title="This source's AC value is preserved but not editable here.">AC</span>
              <StimulusSparkline v-if="s.stimulus && stimulusKnown(s)" :stimulus="s.stimulus" :dc="dcValue(s) || undefined" />
            </div>
            <div v-if="expandedSource === s && s.stimulus && stimulusKnown(s)" class="stim-editor">
              <div v-if="!fnOf(s.stimulus.type).points" class="stim-grid">
                <label v-for="p in positionalParams(s)" :key="p.name" :class="{ warn: !!gapWarnings(s)[p.name] }"
                  :title="gapWarnings(s)[p.name] ? 'Set ' + p.name + ': ' + gapWarnings(s)[p.name] + ' is set and ' + p.name + ' has no default it can be filled with.' : p.label">
                  <span class="pname">{{ p.name }}<b v-if="p.required" class="req">*</b></span>
                  <input :value="stimulusValue(s, p.name)" @input="setStimulusParam(s, p.name, $event.target.value)"
                    :placeholder="p.required ? 'required' : p.default" :aria-label="p.label">
                </label>
              </div>
              <template v-else>
                <div class="pwl-points">
                  <div class="pwl-head"><span>time</span><span>value</span><span></span></div>
                  <div v-for="(pt, j) in s.stimulus.points" :key="j" class="pwl-row">
                    <input :value="pointText(pt, 0)" @input="setPoint(s, j, 0, $event.target.value)" :aria-label="'point ' + (j + 1) + ' time'">
                    <input :value="pointText(pt, 1)" @input="setPoint(s, j, 1, $event.target.value)" :aria-label="'point ' + (j + 1) + ' value'">
                    <button @click="removePoint(s, j)" :disabled="s.stimulus.points.length < 2" :aria-label="'Remove point ' + (j + 1)"><Icon name="delete"/></button>
                  </div>
                </div>
                <div class="row">
                  <button @click="addPoint(s)">+ point</button>
                  <label class="import">Import&hellip;<input type="file" accept=".txt,.csv,.pwl,text/plain,text/csv" @change="importPoints(s, $event)" aria-label="Import PWL points"></label>
                  <span class="spacer"></span>
                </div>
                <div v-if="noticeFor(s)" class="preview-error">{{ noticeFor(s) }}</div>
                <div class="stim-grid">
                  <label v-for="p in namedParams(s)" :key="p.name">
                    <span class="pname">{{ p.name }}</span>
                    <input :value="stimulusValue(s, p.name)" @input="setStimulusParam(s, p.name, $event.target.value)" :placeholder="p.default" :aria-label="p.label">
                  </label>
                </div>
              </template>
              <StimulusPreview :stimulus="s.stimulus" :dc="dcValue(s) || undefined" />
              <div v-if="study.type === 'op'" class="muted note">The operating point uses the stimulus value at t = 0.</div>
            </div>
          </div>
          <div class="row">
            <button @click="addSource">+ Add source</button>
          </div>
          <CopyPrompt v-if="copyPrompt && copyPrompt.section === 'sources'" :prompt="copyPrompt" @close="copyPrompt = null" />
          </ConfigSection>
        </template>
        <template v-else-if="study.sources && study.sources.length">
          <h3>Test harness sources</h3>
          <div v-for="(s, i) in study.sources" :key="i" class="muted">
            {{ s.name }}: {{ (s.nets || []).join(' / ') }}<span v-if="'DC' in s">, DC {{ s.DC }}</span><span v-if="sourceAcValue(s) !== undefined">, AC {{ acText(sourceAcValue(s)) }}</span><span v-if="s.stimulus">, {{ summaryOf(s, Infinity) }}</span>
          </div>
        </template>
      </template>
      <div v-else class="empty">Select a study, or add one.</div>
      </div>
    </aside>
    <div class="splitter" :class="{ drag: dragging === 'config' }" @mousedown.prevent="startDrag('config', $event)"></div>
    </template>

    <Workspace :layout="layout" :studies="config.studies" :statuses="statuses" :results="results" :selected="selectedId" :running="running"
               @activate="selectedId = $event" @run="runStudies([$event])" />
  </div>
  <div v-else class="middle"><div class="empty">Select a project to begin.</div></div>
  `,
  setup() {
    const projects = ref([]);
    const rootPath = ref("");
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
    const NAME_HINT = "This param has a setting but no name: name it, or clear the setting to leave it out.";
    const SETTING_HINT = "This param has a name but no setting: give it one, or clear the name to leave it out.";
    const panels = reactive(loadPanels());
    const dragging = ref("");
    const newProbe = ref("");
    const copyPrompt = ref(null);
    const collapsedSections = reactive(new Set(loadCollapsedSections()));
    const toggleSection = (id) => { if (!collapsedSections.delete(id)) collapsedSections.add(id); };
    // A copy expands its section first, so the result or the clash choice is visible.
    function copyInto(id, copy, studyId) { collapsedSections.delete(id); copy(studyId); }
    const layout = ref(emptyLayout());
    const layoutKey = ref("");
    const stimulusFunctions = ref([]);
    const expandedSource = ref(null);
    const netlistStatus = ref(null);
    const statusError = ref("");
    const exporting = ref(false);
    const settingsOpen = ref(false);
    const simulatorChoices = ref({});

    const current = computed(() => projects.value.find((p) => p.path === selectedPath.value));
    const cliAvailable = computed(() => !!(netlistStatus.value && netlistStatus.value.kicad_cli.available));
    const needsExport = computed(() => !!netlistStatus.value && netlistStatus.value.status !== "current");
    const exportTitle = computed(() => {
      const status = netlistStatus.value;
      if (!status) {
        return statusError.value
          ? `The netlist status could not be checked: ${statusError.value}`
          : "Export the SPICE netlist from the schematic with kicad-cli";
      }
      if (!status.kicad_cli.available) return status.kicad_cli.reason;
      return `Export ${status.netlist} from the schematic with kicad-cli ${status.kicad_cli.version}`;
    });
    const dirty = computed(() => !!config.value && JSON.stringify(config.value) !== snapshot.value);
    const study = computed(() => (config.value ? config.value.studies.find((s) => s.id === selectedId.value) : null));
    const editable = computed(() => !!study.value && EDITABLE_TYPES.includes(study.value.type));
    const runnable = computed(() => (config.value ? config.value.studies.filter(isRunnable).map((s) => s.id) : []));
    const checkedRunnable = computed(() => runnable.value.filter((id) => checked.has(id)));
    const statusOf = (id) => statuses[id] || "idle";

    const editors = useStudyEditors({ config, study, netlist, newProbe, copyPrompt, functions: stimulusFunctions });
    const simulatorEditor = useSimulatorEditor({ config, choices: simulatorChoices });

    const fail = (error) => { message.value = error.message || String(error); messageKind.value = "error"; };
    // A run batch belongs to the project and config it started with: opening a project or loading a
    // config ends it, and a request still in flight is ignored when it returns.
    let runGeneration = 0;
    const cancelRuns = () => { runGeneration += 1; running.value = false; };
    const clearRun = () => { cancelRuns(); checked.clear(); for (const k of Object.keys(statuses)) delete statuses[k]; for (const k of Object.keys(results)) delete results[k]; };

    async function refreshProjects() {
      try { projects.value = await api("GET", "/api/projects"); } catch (error) { fail(error); }
    }

    async function loadConfig() {
      const loaded = await api("GET", "/api/projects/config" + query(selectedPath.value));
      editors.clearResetHistory();
      config.value = loaded.config;
      if (!Array.isArray(config.value.studies)) config.value.studies = [];
      version.value = loaded.version;
      snapshot.value = JSON.stringify(loaded.config);
      conflict.value = false;
      settingsOpen.value = false;
      clearRun();
      // The layout is saved on every change, so reloading the config restores the same tabs and
      // tiles. The saved active pane's active tab's study is selected while it is still in the config, else the first.
      layoutKey.value = workspaceKey(rootPath.value, selectedPath.value);
      layout.value = parseLayout(loadJSON(layoutKey.value, null), config.value.studies);
      const studies = config.value.studies;
      const active = activeTabOf(layout.value);
      selectedId.value = studies.some((s) => s.id === active) ? active : studies.length ? studies[0].id : null;
      if (selectedId.value) showTab(layout.value, selectedId.value);
      await loadNetlist();
    }

    async function loadNetlist() {
      try { netlist.value = await api("GET", "/api/projects/netlist" + query(selectedPath.value)); }
      catch (error) { netlist.value = { available: false, reason: error.message }; }
    }

    // Netlist status (missing / stale / current): polled while the page is visible, and on focus,
    // so saving the schematic in KiCad flags the netlist without a reload. Never exports by itself.
    let checking = false;
    async function checkNetlist() {
      const path = selectedPath.value;
      if (!path || checking || exporting.value) return;
      checking = true;
      try {
        const status = await api("GET", "/api/projects/netlist/status" + query(path));
        if (path === selectedPath.value) { netlistStatus.value = status; statusError.value = ""; }
      } catch (error) {
        // Keep the last known status. Without one the button stays disabled, so say why in its tooltip
        // (e.g. a server started before these routes existed answers 404).
        if (path !== selectedPath.value) return;
        statusError.value = error.status === 404
          ? "the server has no netlist status route; restart kicadspice serve"
          : error.message || String(error);
      }
      finally { checking = false; }
    }
    async function exportNetlist() {
      const path = selectedPath.value;
      if (!path || exporting.value) return;
      exporting.value = true;
      try {
        const status = await api("POST", "/api/projects/netlist/export", { path });
        if (path !== selectedPath.value) return;
        netlistStatus.value = status;
        if (config.value) await loadNetlist();
        await refreshProjects();
      } catch (error) { fail(error); checkNetlist(); }
      finally { exporting.value = false; }
    }
    const NETLIST_POLL_MS = 5000;
    const visible = () => document.visibilityState === "visible";
    setInterval(() => { if (visible()) checkNetlist(); }, NETLIST_POLL_MS);
    document.addEventListener("visibilitychange", () => { if (visible()) checkNetlist(); });
    window.addEventListener("focus", () => checkNetlist());

    let confirmedPath = "";
    async function openProject() {
      if (dirty.value && !confirm("Discard unsaved changes?")) { selectedPath.value = confirmedPath; return; }
      confirmedPath = selectedPath.value;
      cancelRuns();
      editors.clearResetHistory();
      config.value = null; netlist.value = null; netlistStatus.value = null; statusError.value = ""; message.value = ""; conflict.value = false;
      checkNetlist();
      layoutKey.value = ""; layout.value = emptyLayout();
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
          { config: withoutBlankParameters(config.value), version: version.value, overwrite });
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

    function addStudy(type = "op") {
      const id = newStudyId(new Set(config.value.studies.map((s) => s.id)));
      const created = { id, name: "New study", type, probes: { voltage: [], current: [] } };
      if (type === "tran") created.analysis = { ...NEW_TRAN_ANALYSIS };
      if (type === "ac") created.analysis = { ...NEW_AC_ANALYSIS };
      const defs = netlist.value && netlist.value.available ? netlist.value.param_defs || {} : {};
      if (Object.keys(defs).length) created.parameters = Object.entries(defs).map(([param, value]) => ({ param, value }));
      config.value.studies.push(created);
      selectedId.value = id;
    }
    function addStudyFrom(event) {
      const type = event.target.value;
      event.target.value = "";
      if (EDITABLE_TYPES.includes(type)) addStudy(type);
    }
    // The description is shown as text; clicking opens a textarea. Blur saves, Esc discards, Enter is a new line.
    const editingDescription = ref(false);
    const descriptionDraft = ref("");
    const descBox = ref(null);
    let descriptionCancelled = false;
    function openDescription() {
      if (!study.value) return;
      descriptionDraft.value = study.value.description || "";
      descriptionCancelled = false;
      editingDescription.value = true;
      nextTick(() => { if (descBox.value) descBox.value.focus(); });
    }
    function commitDescription() {
      if (descriptionCancelled || !editingDescription.value) return;
      editingDescription.value = false;
      const target = study.value;
      if (!target) return;
      if (!descriptionDraft.value.trim()) delete target.description;
      else if (descriptionDraft.value !== target.description) target.description = descriptionDraft.value;
    }
    function cancelDescription() {
      descriptionCancelled = true;
      editingDescription.value = false;
    }
    // Deleting a study removes its tab and tiles (through syncTabs, once the config has changed).
    function deleteStudy(target) {
      if (!confirm(`Delete study '${studyName(target)}'?`)) return;
      const index = config.value.studies.indexOf(target);
      config.value.studies.splice(index, 1);
      checked.delete(target.id); delete statuses[target.id]; delete results[target.id];
      if (selectedId.value === target.id) {
        const next = config.value.studies[Math.min(index, config.value.studies.length - 1)];
        selectedId.value = next ? next.id : null;
      }
    }
    function toggleChecked(id) { if (!checked.delete(id)) checked.add(id); }

    // Running brings the first study's tab forward as the run (or batch) starts, and never again
    // during it. Each run's tiles go to its own tab.
    async function runStudies(ids) {
      if (running.value || !ids.length) return;
      running.value = true;
      const generation = runGeneration;
      const path = selectedPath.value;
      const live = () => generation === runGeneration;
      selectedId.value = ids[0];
      try {
        if (dirty.value && !(await save())) return;
        for (const id of ids) {
          if (!live()) return;
          const target = config.value.studies.find((s) => s.id === id);
          const tree = layout.value.trees[id];
          if (target && WAVEFORM_TYPES.includes(target.type)) {
            if (!hasWaveformTiles(tree, id)) addWaveformTiles(layout.value, id, probeItems(target));
          } else if (!findTile(tree, id)) addTile(layout.value, id);
          statuses[id] = "running"; delete results[id];
          try {
            const outcome = await api("POST", "/api/projects/run", { path, study_id: id });
            if (!live()) return;
            results[id] = outcome;
            statuses[id] = outcome.status === "ok" ? "ok" : "error";
          } catch (error) {
            if (!live()) return;
            results[id] = { id, status: "error", error: error.message };
            statuses[id] = "error";
          }
        }
      } finally { if (live()) running.value = false; }
    }

    // Drag a side panel's right edge. The workspace keeps at least a third of the window.
    function startDrag(name, event) {
      const startX = event.clientX;
      const startWidth = panels[name].width;
      const { min } = PANEL_DEFAULTS[name];
      dragging.value = name;
      const onMove = (e) => {
        const max = Math.max(min, window.innerWidth * 0.66 - (name === "list" ? 0 : (panels.list.collapsed ? 0 : panels.list.width)));
        panels[name].width = Math.round(Math.min(max, Math.max(min, startWidth + e.clientX - startX)));
      };
      const onUp = () => { dragging.value = ""; window.removeEventListener("mousemove", onMove); window.removeEventListener("mouseup", onUp); };
      window.addEventListener("mousemove", onMove); window.addEventListener("mouseup", onUp);
    }

    watch(panels, (value) => saveJSON(PANELS_KEY, value), { deep: true });
    watch(() => [...collapsedSections], (value) => saveJSON(SECTIONS_KEY, value));
    watch(layout, (value) => { if (layoutKey.value) saveJSON(layoutKey.value, value); }, { deep: true });
    // A tab per study: added, deleted, reloaded or edited outside the UI.
    watch(() => (config.value ? config.value.studies.map((s) => s.id).join("\u0000") : null), () => {
      if (config.value) syncTabs(layout.value, config.value.studies);
    });
    watch(selectedId, () => { copyPrompt.value = null; expandedSource.value = null; cancelDescription(); });
    onMounted(async () => {
      try { rootPath.value = (await api("GET", "/api/info")).root; } catch { /* layouts keyed without a root */ }
      await refreshProjects();
      try { stimulusFunctions.value = await api("GET", "/api/stimulus/functions"); } catch (error) { fail(error); }
      try { simulatorChoices.value = (await api("GET", "/api/simulator")).compatibility; } catch (error) { fail(error); }
    });
    window.addEventListener("beforeunload", (event) => { if (dirty.value) { event.preventDefault(); event.returnValue = ""; } });

    return {
      NAME_HINT, SETTING_HINT, missingName, missingSetting,
      collapsedSections, toggleSection, copyInto, analysisSummary, probesSummary, parametersSummary, sourcesSummary,
      projects, selectedPath, config, netlist, selectedId, checked, statuses, results, running, conflict, message, messageKind,
      panels, dragging, newProbe, copyPrompt, layout, stimulusFunctions, expandedSource, settingsOpen, simulatorChoices,
      netlistStatus, exporting, cliAvailable, needsExport, exportTitle, exportNetlist,
      current, dirty, study, editable, runnable, checkedRunnable, statusOf, STATUS_ICON, EDITABLE_TYPES, isRunnable,
      refreshProjects, openProject, createConfig, reload, save, addStudy, addStudyFrom, deleteStudy, toggleChecked, runStudies, startDrag,
      editingDescription, descriptionDraft, descBox, openDescription, commitDescription, cancelDescription, studyName,
      PROBE_KINDS, probesOf, probeLabel,
      ...editors, ...simulatorEditor,
    };
  },
};

createApp(App).mount("#app");
