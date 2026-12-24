import { createApp, ref, reactive, computed, onMounted, watch, nextTick, provide } from "./vendor/vue.esm-browser.prod.js";
import { Icon } from "./icons.js";
import { Combo, ExprInput, CopyFrom, CopyPrompt, ConfigSection, ProbeTable, ParameterGrid, SweepEditor, useStudyEditors, useSimulatorEditor, withoutBlankParameters, sweptBlankError,
  analysisSummary, probesSummary, parametersSummary, sourcesSummary, createRowDrag, moveEntry,
  copyName, hasAcSource, invalidAcCurrents, withAnalysisForType, NEW_TRAN_ANALYSIS, NEW_AC_ANALYSIS } from "./editors.js";
import { paramsInScope } from "./expr.js";
import { StimulusSparkline, StimulusPreview } from "./stimulus.js";
import { pointSummary, activeAxes, POINT_LIMIT } from "./sweep.js";
import { loadJSON, saveJSON } from "./storage.js";
import { deepLinkTarget, addressWithoutProject } from "./deeplink.js";
import { PROBE_KINDS, probeItems, probesOf, editableProbes } from "./probes.js";
import { Workspace, STATUS_ICON, RUNNABLE_TYPES, emptyLayout, parseLayout, syncTabs, activeTabOf, showTab, findTile, addTile, hasWaveformTiles, addWaveformTiles, clearTab, canonical, tabPlacement, restoreTab } from "./workspace.js";
import { createHistory, createEdits } from "./history.js";
import { performAction, viewOf } from "./actions.js";
import { newPageId, configAction, resultAction, keepOnReload, pageState, sameState, HIDDEN_CLOSE_MS, HIDDEN_REPORT_MS, RECONNECT_MS, LOST_AFTER_MS, serverNotice, sameRoot } from "./sync.js";

// This page's id for the live update stream and the server's page records; kept across reconnects.
const pageId = newPageId();

// Set by the App: called when a request could not reach the server, and told the text to show for it.
let onNetworkError = () => "The connection to the spiceanalyst server was lost.";
let onReachable = () => {};  // called when a request got an answer

async function api(method, url, body) {
  const options = { method, headers: { "X-Spiceanalyst-Page": pageId } };
  if (body !== undefined) {
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(body);
  }
  let response;
  try { response = await fetch(url, options); }
  catch {  // the browser's own text ("NetworkError ...", "Failed to fetch") says nothing useful
    const error = new Error(onNetworkError());
    error.network = true;
    throw error;
  }
  onReachable();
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
// A hierarchical path in canonical form ("/" for the whole design, else "/a/b/"), as the server writes it.
const canonicalSheet = (sheet) => "/" + (sheet || "").split("/").filter(Boolean).map((name) => name + "/").join("");
const withSheet = (path, sheet) => query(path) + (canonicalSheet(sheet) !== "/" ? `&sheet=${encodeURIComponent(sheet)}` : "");
const GROUND_NETS = new Set(["gnd", "0"]);

// Side panels: default and minimum widths (px). Widths and collapsed states are remembered per browser.
const PANELS_KEY = "spiceanalyst:panels";
// Config panel sections the user collapsed, remembered per browser (not per study or project).
const SECTIONS_KEY = "spiceanalyst:sections";
const SECTION_IDS = ["analysis", "probes", "parameters", "sweep", "sources"];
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
const isSwept = (study) => activeAxes(study.sweep).length > 0;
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
const WAVEFORM_TYPES = ["tran", "ac"];
const workspaceKey = (root, project) => `spiceanalyst:workspace:${root}:${project}`;

const App = {
  components: { Icon, Combo, ExprInput, CopyFrom, CopyPrompt, ConfigSection, ProbeTable, ParameterGrid, SweepEditor, Workspace, StimulusSparkline, StimulusPreview },
  template: `
  <div class="topbar">
    <span class="title">spiceanalyst</span>
    <select v-model="selectedPath" @change="openProject" aria-label="Project">
      <option value="" disabled>Select a project&hellip;</option>
      <option v-for="p in projects" :key="p.path" :value="p.path">{{ p.path }}{{ p.has_config ? "" : " (no config)" }}</option>
    </select>
    <button v-if="current && !current.has_config" class="primary" @click="createConfig">Create config</button>
    <button @click="refreshProjects" title="Rescan the project root">Refresh</button>
    <button v-if="current" class="export" :class="{ attention: needsExport }" :disabled="!cliAvailable || exporting" @click="exportNetlist"
      :title="exportTitle">{{ exporting ? "Exporting\u2026" : "Export netlist" }}</button>
    <span class="spacer"></span>
    <span class="undo-message" role="status" aria-live="polite">{{ undoMessage }}</span>
    <span v-if="dirty" class="dirty">unsaved changes</span>
    <button class="primary" :disabled="!config || !dirty" @click="save()">Save</button>
  </div>
  <div v-if="serverBanner" class="banner error server-state" role="alert">
    <span>{{ serverBanner }}</span>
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
  <div v-if="runWarning" class="banner error run-warning" role="status">
    <span>{{ runWarning }}</span>
    <span class="spacer"></span>
    <button @click="warningDismissed = true">Dismiss</button>
  </div>
  <div v-if="needsExport" class="banner error netlist-status">
    <span v-if="netlistStatus.status === 'missing'">No netlist yet. Probes and refs are free text until it is exported.<template v-if="netlistStatus.legacy"> Found {{ netlistStatus.legacy }} beside the schematic: netlists now live in the _spice folder. Export the netlist again, or move that file into _spice/.</template></span>
    <span v-else>The schematic was saved after the netlist was exported, so studies would run on the old circuit.</span>
    <span v-if="netlistStatus.problem">{{ netlistStatus.problem }}</span>
    <span v-if="cliChecking">Checking kicad-cli&hellip;</span>
    <span v-else-if="!cliAvailable">Export it from KiCad (Export &rsaquo; Netlist &rsaquo; SPICE) and save it as {{ netlistStatus.netlist }}: {{ netlistStatus.kicad_cli.reason }}</span>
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
        <li v-for="s in config.studies" :key="s.id" class="study" :class="{ selected: s.id === selectedId }" @click="act('select_study', s.id)" data-action="select_study">
          <input type="checkbox" :disabled="!isRunnable(s)" :checked="checked.has(s.id)" @click.stop @change="toggleChecked(s.id)" :aria-label="'Select ' + studyName(s)">
          <span class="status" :class="statusOf(s.id)" :title="statusOf(s.id)"><Icon v-if="STATUS_ICON[statusOf(s.id)]" :name="STATUS_ICON[statusOf(s.id)]"/></span>
          <span class="label">{{ studyName(s) }}</span>
          <span class="badge">{{ s.type }}</span>
          <template v-if="isRunnable(s)">
            <button v-if="isSweeping(s.id)" class="run-one" data-action="cancel" :disabled="results[s.id].sweep.cancelling" @click.stop="act('cancel', s.id)" :title="'Cancel ' + studyName(s)" :aria-label="'Cancel ' + studyName(s)"><Icon name="stop_circle"/></button>
            <button v-else-if="isSwept(s)" class="run-one" data-action="run_sweep" :disabled="running || statusOf(s.id) === 'running'" @click.stop="act('run_sweep', s.id)" :title="'Run sweep ' + studyName(s)" :aria-label="'Run sweep ' + studyName(s)"><Icon name="playlist_play"/></button>
            <button class="run-one" data-action="run" :disabled="running || statusOf(s.id) === 'running'" @click.stop="act('run', s.id)" :title="isSwept(s) ? 'Run ' + studyName(s) + ' once' : 'Run ' + studyName(s)" :aria-label="'Run ' + studyName(s)"><Icon name="play_circle"/></button>
          </template>
          <button class="copy-one" :disabled="running || statusOf(s.id) === 'running'" @click.stop="copyStudy(s)" :title="'Copy ' + studyName(s)" :aria-label="'Copy ' + studyName(s)"><Icon name="content_copy"/></button>
          <button class="delete-one" :disabled="running || statusOf(s.id) === 'running'" @click.stop="deleteStudy(s)" :title="'Delete ' + studyName(s)" :aria-label="'Delete ' + studyName(s)"><Icon name="delete"/></button>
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
        <div v-if="!editable" class="muted note">Read-only: this is a {{ study.type }} study; only op, tran and ac studies can be edited here.</div>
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
          <div v-if="showSheetField" class="field"><label for="f-sheet">Sheet</label>
            <select id="f-sheet" class="grow" :class="{ warn: sheetMissing }" :value="sheetValue" @change="setSheet($event.target.value)"
              :title="sheetMissing ? 'No sheet ' + study.sheet + ' in the design: the study runs on a netlist that can no longer be exported.' : 'The sheet this study simulates, as the root'">
              <option value="">Whole design</option>
              <option v-for="s in sheetChoices" :key="s.path" :value="s.path">{{ s.path }}</option>
              <option v-if="sheetMissing" :value="study.sheet">{{ study.sheet }} (not found)</option>
            </select></div>
          <div v-if="showSheetField && missingNets" class="note sheet-note">{{ missingNets }}
            {{ missingNets === 1 ? "probe or source net is" : "probe or source nets are" }} not in this sheet's netlist.</div>

          <ConfigSection id="analysis" title="Analysis" :summary="analysisSummary(study)"
            :collapsed="collapsedSections.has('analysis')" @toggle="toggleSection">
            <div class="analysis">
              <label class="src type-row"><span>Type</span>
                <select :value="study.type" :disabled="statusOf(study.id) === 'running'" @change="changeType(study, $event)" aria-label="Type">
                  <option v-for="t in EDITABLE_TYPES" :key="t" :value="t">{{ t }}</option>
                </select></label>
            </div>
            <div v-if="invalidAcBanner && invalidAcBanner.studyId === study.id" class="type-notice" role="alert">
              <span>An ac study can probe only branch currents (a voltage source, a harness source, an inductor, or an E or H source). These probes cannot be used:
                {{ invalidAcBanner.probes.map((p) => 'I(' + p + ')').join(', ') }}.</span>
              <span class="notice-actions"><button @click="deleteInvalidAcProbes">Delete invalid probes</button><button @click="invalidAcBanner = null">Dismiss</button></span>
            </div>
            <div v-if="showAcHint" class="type-notice info" role="note">This study sets no AC value on any source, so unless a source in the schematic already has one the AC response will be zero.
              Set one on a test harness source, or as a source part's <code>ac</code> setting.</div>
            <div v-if="study.type === 'tran'" class="analysis">
              <label v-for="k in ['tstep', 'tstop', 'tstart']" :key="k" class="src"><span>{{ k }}</span>
                <ExprInput :value="analysisValue(study, k)" @input="setAnalysis(study, k, $event.target.value)"
                  :placeholder="k === 'tstart' ? 'optional' : 'e.g. 1u'" :aria-label="k" /></label>
              <label class="src uic"><input type="checkbox" :checked="study.analysis && study.analysis.uic === true"
                @change="setUic(study, $event.target.checked)" aria-label="uic"> UIC</label>
            </div>
            <div v-else-if="study.type === 'ac'" class="analysis">
              <label class="src"><span>sweep</span>
                <select :value="(study.analysis || {}).variation || ''" @change="setAnalysis(study, 'variation', $event.target.value)" aria-label="variation">
                  <option value="dec">Decade</option><option value="oct">Octave</option><option value="lin">Linear</option>
                </select></label>
              <label class="src points"><span>{{ pointsLabel(study) }}</span>
                <input :value="analysisValue(study, 'points')" @input="setPoints(study, $event.target.value)" placeholder="e.g. 20" :aria-label="pointsLabel(study)"></label>
              <label v-for="k in ['fstart', 'fstop']" :key="k" class="src"><span>{{ k }}</span>
                <ExprInput :value="analysisValue(study, k)" @input="setAnalysis(study, k, $event.target.value)"
                  :placeholder="k === 'fstart' ? 'e.g. 10' : 'e.g. 1Meg'" :aria-label="k" /></label>
            </div>
            <div v-else class="op-note"><Icon name="info"/><span>The operating point uses the stimulus value at t = 0.</span></div>
          </ConfigSection>

          <ConfigSection id="probes" title="Probes" :summary="probesSummary(study)" :collapsed="collapsedSections.has('probes')" @toggle="toggleSection">
            <template #actions><CopyFrom label="Copy probes from" :candidates="probeCopyCandidates" @pick="copyInto('probes', copyProbes, $event)" /></template>
          <div class="probe-tables">
            <ProbeTable kind="voltage" title="Voltage" :probes="probesOf(study, 'voltage')" :options="probeOptions" placeholder="+ net" @edit="editProbes('voltage', $event)" />
            <ProbeTable kind="current" title="Current" :probes="probesOf(study, 'current')" :options="currentOptions" placeholder="+ element" @edit="editProbes('current', $event)" />
          </div>
          </ConfigSection>

          <ConfigSection id="parameters" title="Parameters" :summary="parametersSummary(study)" :collapsed="collapsedSections.has('parameters')" @toggle="toggleSection">
            <template #actions><CopyFrom label="Copy parameters from" :candidates="parameterCopyCandidates" @pick="copyInto('parameters', copyParameters, $event)" /></template>
          <ParameterGrid :entries="study.parameters || []" :editors="parameterEditors" @edit="editParameters" />
          <CopyPrompt v-if="copyPrompt && copyPrompt.section === 'parameters'" :prompt="copyPrompt" @close="copyPrompt = null" />
          </ConfigSection>

          <ConfigSection id="sweep" title="Sweep" :summary="sweepSummary(study).text" :summary-warn="sweepSummary(study).warn"
            :summary-title="sweepSummary(study).warn ? sweepSummary(study).text + ': a sweep of more than ' + POINT_LIMIT + ' points needs --force-sweep to run.' : ''"
            :collapsed="collapsedSections.has('sweep')" @toggle="toggleSection">
          <SweepEditor :study="study" :editors="parameterEditors" />
          </ConfigSection>

          <ConfigSection id="sources" title="Test harness sources" :summary="sourcesSummary(study)" :collapsed="collapsedSections.has('sources')" @toggle="toggleSection">
            <template #actions><CopyFrom label="Copy sources from" :candidates="sourceCopyCandidates" @pick="copyInto('sources', copySources, $event)" /></template>
          <div class="stable" ref="sourceTable">
          <div class="shead"><span></span><span>name</span><span>+ net</span><span>&minus; net</span><span>DC</span><span>AC</span><span title="AC phase in degrees">&ang;</span><span></span></div>
          <div v-for="(s, i) in study.sources || []" :key="i" class="srow" :class="{ open: expandedSource === s, dragged: sourceDrag.drag && sourceDrag.drag.active && sourceDrag.drag.from === i }" :data-source="i"
            @focusin="focusedSource = i" @focusout="leaveSource">
            <div class="sfields">
              <button type="button" class="shandle" title="Drag to reorder" :aria-label="'Move source' + (s.name ? ' ' + s.name : '')"
                @pointerdown="sourceRowDrag.start(i, $event)" @keydown="moveSourceByKey(i, $event)"><Icon name="drag_indicator"/></button>
              <input :value="s.name ?? ''" @input="s.name = $event.target.value" placeholder="name" :aria-label="'Name of source ' + (s.name || '')" class="src-name"
                :class="{ warn: !!nameClash(s) }" :title="nameClash(s) ? 'V' + s.name + ' clashes with netlist element ' + nameClash(s) + '.' : 'Source name (the element is V<name>)'">
              <span class="net net-pos" :class="{ warnwrap: unknownNet(s.nets[0]) }" :title="unknownNet(s.nets[0]) ? 'Net not found in the netlist.' : ''">
                <Combo v-model="s.nets[0]" :options="sourceNets" placeholder="+ net" :label="'Positive net of ' + (s.name || 'source')" /></span>
              <span class="net net-neg" :class="{ warnwrap: unknownNet(s.nets[1]) }" :title="unknownNet(s.nets[1]) ? 'Net not found in the netlist.' : ''">
                <Combo v-model="s.nets[1]" :options="sourceNets" placeholder="&minus; net" :label="'Negative net of ' + (s.name || 'source')" /></span>
              <ExprInput :value="dcValue(s)" @input="setDc(s, $event.target.value)" placeholder="0" title="DC value, e.g. 12 or 450m" :aria-label="'DC of ' + (s.name || 'source')" />
              <template v-if="sourceAcKnown(s)">
                <ExprInput :value="sourceAc(s, 'mag')" @input="setSourceAc(s, 'mag', $event.target.value)" placeholder="&ndash;"
                  title="AC magnitude for ac studies, e.g. 1" :aria-label="'AC of ' + (s.name || 'source')" />
                <ExprInput :value="sourceAc(s, 'phase')" @input="setSourceAc(s, 'phase', $event.target.value)" :disabled="!sourceAc(s, 'mag')"
                  placeholder="0" title="AC phase in degrees" :aria-label="'AC phase of ' + (s.name || 'source')" />
              </template>
              <span v-else class="badge warn ac-span" title="This source's AC value is preserved but not editable here.">AC</span>
              <button class="remove" @click="removeSource(i); focusedSource = null" :aria-label="'Remove source ' + s.name" :title="'Remove source ' + s.name"><Icon name="delete"/></button>
            </div>
            <div v-if="s.stimulus || focusedSource === i" class="sstim">
              <select v-if="stimulusKnown(s)" class="fn" :value="stimulusType(s)" @change="setFunction(s, $event.target.value); if ($event.target.value) expandedSource = s"
                :aria-label="'Stimulus function of ' + (s.name || 'source')">
                <option value="">DC only</option>
                <option v-for="f in stimulusFunctions" :key="f.name" :value="f.name">{{ f.name }}</option>
              </select>
              <span v-else class="badge" :title="'Stimulus type ' + s.stimulus.type + ' is preserved but not editable here.'">{{ s.stimulus.type }}</span>
              <span v-if="s.stimulus && stimulusKnown(s)" class="summary" :title="summaryOf(s, Infinity)">{{ summaryOf(s) }}</span>
              <span v-else class="spacer"></span>
              <StimulusSparkline v-if="s.stimulus && stimulusKnown(s)" :stimulus="s.stimulus" :dc="dcValue(s) || undefined" />
              <button v-if="s.stimulus && stimulusKnown(s)" class="expand" @click="expandedSource = expandedSource === s ? null : s"
                :aria-expanded="expandedSource === s" :aria-label="(expandedSource === s ? 'Collapse ' : 'Edit stimulus of ') + s.name"
                :title="expandedSource === s ? 'Hide stimulus editor' : 'Edit stimulus'"><Icon :name="expandedSource === s ? 'collapse_content' : 'expand_content'"/></button>
            </div>
            <div v-if="expandedSource === s && s.stimulus && stimulusKnown(s)" class="stim-editor">
              <div v-if="!fnOf(s.stimulus.type).points" class="stim-grid">
                <label v-for="p in positionalParams(s)" :key="p.name" :class="{ warn: !!gapWarnings(s)[p.name] }"
                  :title="gapWarnings(s)[p.name] ? 'Set ' + p.name + ': ' + gapWarnings(s)[p.name] + ' is set and ' + p.name + ' has no default it can be filled with.' : p.label">
                  <span class="pname">{{ p.name }}<b v-if="p.required" class="req">*</b></span>
                  <ExprInput :value="stimulusValue(s, p.name)" @input="setStimulusParam(s, p.name, $event.target.value)"
                    :placeholder="p.required ? 'required' : p.default" :aria-label="p.label" />
                </label>
              </div>
              <template v-else>
                <div class="pwl-points">
                  <div class="pwl-head"><span>time</span><span>value</span><span></span></div>
                  <div v-for="(pt, j) in s.stimulus.points" :key="j" class="pwl-row">
                    <ExprInput :value="pointText(pt, 0)" @input="setPoint(s, j, 0, $event.target.value)" :aria-label="'point ' + (j + 1) + ' time'" />
                    <ExprInput :value="pointText(pt, 1)" @input="setPoint(s, j, 1, $event.target.value)" :aria-label="'point ' + (j + 1) + ' value'" />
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
                    <ExprInput :value="stimulusValue(s, p.name)" @input="setStimulusParam(s, p.name, $event.target.value)" :placeholder="p.default" :aria-label="p.label" />
                  </label>
                </div>
              </template>
              <StimulusPreview :stimulus="s.stimulus" :dc="dcValue(s) || undefined" />
            </div>
          </div>
          <div class="sadd">
            <input v-model="newSourceName" placeholder="+ source" aria-label="Add source" title="Type a name to add a source"
              @keydown.enter.prevent="commitNewSource" @keydown.esc="newSourceName = ''" @blur="commitNewSource">
          </div>
          <div v-if="sourceDrag.drag && sourceDrag.drag.active && sourceDrag.drag.to !== null" class="drop-bar" :style="{ top: sourceDrag.drag.barY + 'px' }"></div>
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

    <Workspace ref="workspaceRef" :dispatch="act" :layout="layout" :studies="config.studies" :statuses="statuses" :results="results" :selected="selectedId" :running="running"
               @activate="selectedId = $event" />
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
    // The warning of a result shown (an old ngspice), once however many results have it.
    const warningDismissed = ref(false);
    const runWarning = computed(() => (warningDismissed.value ? "" : (Object.values(results).find((r) => r.warning) || {}).warning || ""));
    const panels = reactive(loadPanels());
    const dragging = ref("");
    const copyPrompt = ref(null);
    const collapsedSections = reactive(new Set(loadCollapsedSections()));
    const toggleSection = (id) => { if (!collapsedSections.delete(id)) collapsedSections.add(id); };
    // A copy expands its section first, so the result or the clash choice is visible.
    function copyInto(id, copy, studyId) { collapsedSections.delete(id); focusedSource.value = null; copy(studyId); }
    // The analysis each study had with each type this session: id -> type -> analysis (see withAnalysisForType).
    let analysisMemory = {};
    // After a change to ac: the invalid current probes found (a banner), and the AC source reminder. Each is
    // kept for one study and closes when another study is selected, the type changes again or a project opens.
    const invalidAcBanner = ref(null);
    const acHint = ref(null);
    const closeTypeNotices = () => { invalidAcBanner.value = null; acHint.value = null; };
    const layout = ref(emptyLayout());
    const layoutKey = ref("");
    const stimulusFunctions = ref([]);
    const expandedSource = ref(null);
    // Source table: the source holding focus (its "DC only" stimulus line shows), and the add row's text.
    const focusedSource = ref(null);
    const newSourceName = ref("");
    // Reordering sources: the parameter grid's handle drag and arrow keys (createRowDrag).
    const sourceTable = ref(null);
    const sourceDrag = reactive({ drag: null });
    const sourceRowDrag = createRowDrag(sourceDrag, {
      container: () => sourceTable.value,
      rows: () => [...sourceTable.value.querySelectorAll(":scope > .srow")],
      count: () => (study.value.sources || []).length,
      move: (from, to) => {
        let moved = false;
        undoable(() => `move source ${study.value.sources[from].name || from + 1}`, () => {
          moved = moveEntry(study.value.sources, from, to);
          if (moved) focusedSource.value = null;
        });
        return moved;
      },
    });
    function moveSourceByKey(index, event) {
      const to = event.key === "ArrowUp" ? index - 1 : index + 1;
      if (!sourceRowDrag.key(index, event)) return;
      nextTick(() => {
        const handle = document.querySelector(`.stable [data-source="${to}"] .shandle`);
        if (handle) handle.focus();
      });
    }
    function leaveSource(event) {
      if (!event.currentTarget.contains(event.relatedTarget)) focusedSource.value = null;
    }
    function commitNewSource() {
      const index = editors.addSource(newSourceName.value);
      newSourceName.value = "";
      if (index < 0) return;
      nextTick(() => {
        const input = document.querySelector(`.stable [data-source="${index}"] .net-pos input`);
        if (input) input.focus();
      });
    }
    const netlistStatus = ref(null);
    const sheets = ref([]);
    const statusError = ref("");
    const exporting = ref(false);
    const settingsOpen = ref(false);
    const simulatorChoices = ref({});

    const current = computed(() => projects.value.find((p) => p.path === selectedPath.value));
    // kicad-cli can export unless it is known to be missing: while its first (slow) version check runs,
    // the server reports "checking", and an export still goes ahead.
    const cliChecking = computed(() => !!(netlistStatus.value && netlistStatus.value.kicad_cli.checking));
    const cliAvailable = computed(() => !!(netlistStatus.value && (netlistStatus.value.kicad_cli.available || cliChecking.value)));
    const needsExport = computed(() => !!netlistStatus.value && netlistStatus.value.status !== "current");
    const exportTitle = computed(() => {
      const status = netlistStatus.value;
      if (!status) {
        return statusError.value
          ? `The netlist status could not be checked: ${statusError.value}`
          : "Export the SPICE netlist from the schematic with kicad-cli";
      }
      if (status.kicad_cli.checking) return `${status.kicad_cli.reason} Export ${status.netlist} from the schematic with kicad-cli.`;
      if (!status.kicad_cli.available) return status.kicad_cli.reason;
      const version = status.kicad_cli.version ? ` ${status.kicad_cli.version}` : "";
      return `Export ${status.netlist} from the schematic with kicad-cli${version}`;
    });
    const dirty = computed(() => !!config.value && JSON.stringify(config.value) !== snapshot.value);
    const study = computed(() => (config.value ? config.value.studies.find((s) => s.id === selectedId.value) : null));
    const editable = computed(() => !!study.value && EDITABLE_TYPES.includes(study.value.type));
    // The netlist the pickers, status and Export button work on: the selected study's sheet (unsaved
    // value included), or the whole design's when the study has none or no study is selected.
    const studySheet = computed(() => canonicalSheet(study.value && typeof study.value.sheet === "string" ? study.value.sheet : ""));
    const sheetChoices = computed(() => sheets.value.filter((s) => s.path !== "/"));
    const showSheetField = computed(() => !!study.value && (sheetChoices.value.length > 0 || !!study.value.sheet));
    const sheetMissing = computed(() => !!study.value && !!study.value.sheet && studySheet.value !== "/"
      && !sheetChoices.value.some((s) => s.path === studySheet.value));
    const sheetValue = computed(() => {
      if (!study.value || studySheet.value === "/") return "";
      return sheetMissing.value ? study.value.sheet : studySheet.value;
    });
    function setSheet(value) {
      if (!study.value) return;
      if (value) study.value.sheet = value; else delete study.value.sheet;
    }
    // Voltage probes and source nets of the study that the chosen sheet's netlist doesn't have.
    const missingNets = computed(() => {
      const s = study.value;
      if (!s || !netlist.value || !netlist.value.available) return 0;
      const known = new Set((netlist.value.nets || []).map((n) => n.toLowerCase()));
      const named = [...probesOf(s, "voltage"), ...(s.sources || []).flatMap((src) => src.nets || [])]
        .filter((n) => typeof n === "string" && n && !GROUND_NETS.has(n.toLowerCase()));
      return new Set(named.map((n) => n.toLowerCase()).filter((n) => !known.has(n))).size;
    });
    const showAcHint = computed(() => !!study.value && !!acHint.value && acHint.value.studyId === study.value.id
      && study.value.type === "ac" && !hasAcSource(study.value));
    const runnable = computed(() => (config.value ? config.value.studies.filter(isRunnable).map((s) => s.id) : []));
    const checkedRunnable = computed(() => runnable.value.filter((id) => checked.has(id)));
    const statusOf = (id) => statuses[id] || "idle";

    // --- Undo and redo: one history of config snapshots (see history.js) ---
    // Every committed change is a step. Labelled actions are wrapped in `undoable`; every other change is
    // caught by the config watcher below and recorded as an edit. `baseline` is the config's JSON as of the
    // last recorded step (or load); a change is recorded only when the JSON differs from it, so writes that
    // change nothing, and the restore itself, record nothing.
    const history = createHistory({ cap: 100 });
    const edits = createEdits();
    const undoMessage = ref("");
    let undoMessageTimer = null;
    let editTimer = null;
    let baseline = "";
    let suppress = 0;
    const EDIT_QUIET_MS = 500;
    const UNDO_MESSAGE_MS = 4000;
    const json = () => (config.value ? JSON.stringify(config.value) : "");
    const cloneTree = (tree) => (tree ? JSON.parse(JSON.stringify(tree)) : null);
    function showUndoMessage(text) {
      undoMessage.value = text;
      clearTimeout(undoMessageTimer);
      undoMessageTimer = setTimeout(() => { undoMessage.value = ""; }, UNDO_MESSAGE_MS);
    }
    // Forget all steps and any pending edit: a config was loaded, or a project opened.
    function resetUndo() {
      history.clear(); edits.drop();
      clearTimeout(editTimer); editTimer = null;
      clearTimeout(undoMessageTimer); undoMessage.value = "";
      baseline = json();
    }
    // The text fields (text-like inputs, text areas, editable text) keep the browser's own undo.
    const NON_TEXT_INPUTS = new Set(["checkbox", "radio", "button", "range", "color", "file", "submit", "reset", "image"]);
    function isTextField(el) {
      if (!el || !el.tagName) return false;
      if (el.isContentEditable || el.tagName === "TEXTAREA") return true;
      return el.tagName === "INPUT" && !NON_TEXT_INPUTS.has((el.type || "text").toLowerCase());
    }
    // Page state a step needs to bring back what an action threw away, per study id.
    function captureSide() {
      const studies = {};
      for (const s of (config.value ? config.value.studies : [])) {
        studies[s.id] = { result: results[s.id], status: statuses[s.id], checked: checked.has(s.id),
          placement: tabPlacement(layout.value, s.id), tree: cloneTree(layout.value.trees[s.id]) };
      }
      return { studies };
    }
    // Notice the config's changes since the last step: they open or extend the pending edit, or finish the
    // previous one when another item changed. With focus in a text field the edit waits for that field's
    // change or focusout; otherwise it is committed after a quiet period.
    function observe() {
      if (!config.value || suppress) return;
      const flushed = edits.observe(baseline, json(), { field: isTextField(document.activeElement), side: captureSide });
      if (flushed) { history.record(flushed); baseline = flushed.after; }
      clearTimeout(editTimer); editTimer = null;
      const pending = edits.pending();
      if (pending && !pending.field) editTimer = setTimeout(commitPending, EDIT_QUIET_MS);
    }
    function commitPending() {
      if (!config.value) { edits.drop(); return; }
      observe();
      clearTimeout(editTimer); editTimer = null;
      const edit = edits.take();
      if (edit) { history.record(edit); baseline = edit.after; }
    }
    // One labelled step around an action: commits any pending edit, runs `fn`, and records the config as it
    // was before only when `fn` changed it. `label` may be a function, evaluated before `fn` runs.
    function undoable(label, fn) {
      if (!config.value || suppress) return fn();
      commitPending();
      suppress += 1;
      try {
        const before = json();
        const side = captureSide();
        const text = typeof label === "function" ? label() : label;
        const result = fn();
        const after = json();
        if (after !== before) history.record({ label: text, before, side });
        baseline = after;
        return result;
      } finally { suppress -= 1; }
    }
    provide("undoable", undoable);
    // Put the config in `state` (a JSON string), with the page state `side` it was recorded with: studies
    // that come back get their result, status, checked state and tab; studies that go lose them as a delete
    // does; a study whose type differs gets the result, status and tiles of that state.
    function applyState(state, side) {
      const studiesNow = new Map(config.value.studies.map((s) => [s.id, s]));
      const oldIndex = config.value.studies.findIndex((s) => s.id === selectedId.value);
      const target = JSON.parse(state);
      if (!Array.isArray(target.studies)) target.studies = [];
      const saved = (side && side.studies) || {};
      config.value = target;
      const targetIds = new Set(target.studies.map((s) => s.id));
      for (const s of target.studies) {
        const was = studiesNow.get(s.id);
        const kept = saved[s.id];
        if (was && was.type === s.type) continue;
        if (kept && kept.result) results[s.id] = kept.result; else delete results[s.id];
        if (kept && kept.status) statuses[s.id] = kept.status; else delete statuses[s.id];
        if (!was) {
          if (kept && kept.checked) checked.add(s.id);
          restoreTab(layout.value, s.id, kept && kept.placement, cloneTree(kept && kept.tree));
        } else layout.value.trees[s.id] = cloneTree(kept && kept.tree);
      }
      for (const id of studiesNow.keys()) {
        if (targetIds.has(id)) continue;
        checked.delete(id); delete statuses[id]; delete results[id];
      }
      if (selectedId.value !== null && !targetIds.has(selectedId.value)) {
        const next = target.studies[Math.min(Math.max(oldIndex, 0), target.studies.length - 1)];
        selectedId.value = next ? next.id : null;
      }
      copyPrompt.value = null; closeTypeNotices(); expandedSource.value = null; focusedSource.value = null;
      sourceRowDrag.end(); cancelDescription();
    }
    const anyRunning = () => running.value || Object.values(statuses).includes("running");
    function stepHistory(kind) {
      const undo = kind === "undo";
      commitPending();
      if (!(undo ? history.canUndo() : history.canRedo())) return false;
      if (anyRunning()) { showUndoMessage("Undo is not available while studies are running."); return true; }
      const step = (undo ? history.undo : history.redo)(json(), captureSide());
      suppress += 1;
      try { applyState(step.state, step.side); baseline = json(); } finally { suppress -= 1; }
      showUndoMessage(`${undo ? "Undone" : "Reapplied"}: ${step.label}`);
      return true;
    }
    function onHistoryKey(event) {
      if (!config.value || !(event.ctrlKey || event.metaKey) || event.altKey || isTextField(event.target)) return;
      const key = event.key.toLowerCase();
      const kind = key === "z" ? (event.shiftKey ? "redo" : "undo")
        : key === "y" && event.ctrlKey && !event.metaKey && !event.shiftKey ? "redo" : null;
      if (kind && stepHistory(kind)) event.preventDefault();
    }
    document.addEventListener("keydown", onHistoryKey);
    // A text field's change or focusout commits what was typed there (and anything else pending).
    const onFieldDone = (event) => { if (isTextField(event.target)) commitPending(); };
    document.addEventListener("change", onFieldDone);
    document.addEventListener("focusout", onFieldDone);

    const editors = useStudyEditors({ config, study, netlist, copyPrompt, functions: stimulusFunctions, undoable });
    // The .param names expression fields offer (see ExprInput): the study's entries, then the netlist's.
    provide("exprNames", (exclude) => paramsInScope(study.value, editors.paramDefs(), exclude));
    const simulatorEditor = useSimulatorEditor({ config, choices: simulatorChoices, undoable });

    // "ok", "stopped" (the server said so), "lost" (the connection broke) or "moved" (another server's root).
    const serverState = ref("ok");
    const serverRoot = ref("");  // the root the address serves after "moved"
    const serverBanner = computed(() => serverNotice({
      state: serverState.value, unsaved: dirty.value || editingDescription.value, project: selectedPath.value, root: serverRoot.value, home: rootPath.value,
    }));
    onNetworkError = () => {
      if (serverState.value === "ok") serverState.value = "lost";
      return serverNotice({ state: serverState.value, unsaved: dirty.value || editingDescription.value, project: selectedPath.value, root: serverRoot.value, home: rootPath.value });
    };
    onReachable = () => { if (serverState.value === "lost" && streamOpen) serverState.value = "ok"; };  // a request got through on an open stream
    // A network failure is already said by the server banner.
    const fail = (error) => { if (error && error.network) return; message.value = error.message || String(error); messageKind.value = "error"; };
    // A run batch belongs to the project and config it started with: opening a project or loading a
    // config ends it, and a request still in flight is ignored when it returns.
    let runGeneration = 0;
    // Sweeps this page is following: study id -> sweep id. Leaving the project stops following them
    // but does not cancel them: they finish on the server, and reopening the project reattaches.
    const sweepsInFlight = new Map();
    const cancelRuns = () => {
      runGeneration += 1; running.value = false;
      sweepsInFlight.clear();
    };
    const clearRun = () => { cancelRuns(); checked.clear(); for (const k of Object.keys(statuses)) delete statuses[k]; for (const k of Object.keys(results)) delete results[k]; };

    async function refreshProjects() {
      try { projects.value = await api("GET", "/api/projects"); } catch (error) { fail(error); }
    }

    async function loadConfig() {
      const loaded = await api("GET", "/api/projects/config" + query(selectedPath.value));
      analysisMemory = {}; closeTypeNotices();
      config.value = loaded.config;
      if (!Array.isArray(config.value.studies)) config.value.studies = [];
      resetUndo();  // after the normalising above: loading is not a step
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
      restoreResults();
      await loadNetlist();
    }

    async function loadNetlist() {
      const path = selectedPath.value, sheet = studySheet.value;
      let loaded;
      try { loaded = await api("GET", "/api/projects/netlist" + withSheet(path, sheet)); }
      catch (error) { loaded = { available: false, reason: error.message }; }
      if (path === selectedPath.value && sheet === studySheet.value) netlist.value = loaded;
    }
    async function loadSheets() {
      const path = selectedPath.value;
      let listed = [];
      try { listed = await api("GET", "/api/projects/sheets" + query(path)); } catch { /* a flat list: no Sheet field */ }
      if (path === selectedPath.value) sheets.value = listed;
    }

    // Netlist status (missing / stale / current): polled while the page is visible, and on focus,
    // so saving the schematic in KiCad flags the netlist without a reload. Never exports by itself.
    let checking = false;
    async function checkNetlist() {
      const path = selectedPath.value, sheet = studySheet.value;
      if (!path || checking || exporting.value) return;
      checking = true;
      try {
        const status = await api("GET", "/api/projects/netlist/status" + withSheet(path, sheet));
        if (path === selectedPath.value && sheet === studySheet.value) { netlistStatus.value = status; statusError.value = ""; }
      } catch (error) {
        // Keep the last known status. Without one the button stays disabled, so say why in its tooltip
        // (e.g. a server started before these routes existed answers 404).
        if (path !== selectedPath.value) return;
        statusError.value = error.status === 404
          ? "the server has no netlist status route; restart spiceanalyst serve"
          : error.message || String(error);
      }
      finally {
        checking = false;
        // The study or its sheet changed while this check ran: check the new netlist now.
        if (path === selectedPath.value && sheet !== studySheet.value) checkNetlist();
      }
    }
    async function exportNetlist() {
      const path = selectedPath.value, sheet = studySheet.value;
      if (!path || exporting.value) return;
      exporting.value = true;
      try {
        const status = await api("POST", "/api/projects/netlist/export", sheet === "/" ? { path } : { path, sheet });
        if (path !== selectedPath.value || sheet !== studySheet.value) return;
        netlistStatus.value = status;
        if (config.value) await loadNetlist();
        await Promise.all([refreshProjects(), loadSheets()]);
      } catch (error) { fail(error); checkNetlist(); }
      finally { exporting.value = false; }
    }
    const NETLIST_POLL_MS = 5000;
    const visible = () => document.visibilityState === "visible";
    setInterval(() => { if (visible()) checkNetlist(); }, NETLIST_POLL_MS);
    document.addEventListener("visibilitychange", () => { if (visible()) checkNetlist(); });
    window.addEventListener("focus", () => checkNetlist());

    let confirmedPath = "";
    // The load openProject has in progress: the page reports no project until it ends, and answers an
    // agent's request only after it (see reportState, onAction, onState).
    const projectLoad = ref(null);
    async function openProject() {
      const load = loadProject();
      projectLoad.value = load;
      try { await load; } finally { if (projectLoad.value === load) projectLoad.value = null; }
    }
    const loadEnded = () => (projectLoad.value ? projectLoad.value.catch(() => {}) : Promise.resolve());
    async function loadProject() {
      if (dirty.value && !confirm("Discard unsaved changes?")) { selectedPath.value = confirmedPath; return; }
      confirmedPath = selectedPath.value;
      cancelRuns();
      analysisMemory = {}; closeTypeNotices();
      config.value = null;
      resetUndo(); netlist.value = null; netlistStatus.value = null; sheets.value = []; statusError.value = ""; message.value = ""; conflict.value = false;
      checkNetlist();
      loadSheets();
      layoutKey.value = ""; layout.value = emptyLayout();
      if (current.value && current.value.has_config) {
        try { await loadConfig(); } catch (error) { fail(error); }
      }
    }

    async function createConfig() {
      loadingCreated = true;  // this page's own create: no second load from its config event
      try {
        await api("POST", "/api/projects", { path: selectedPath.value });
        await refreshProjects();
        await loadConfig();
      } catch (error) { fail(error); } finally { loadingCreated = false; }
    }

    async function reload() {
      try { await loadConfig(); message.value = ""; } catch (error) { fail(error); }
    }

    async function save(overwrite = false) {
      commitPending();
      const blank = sweptBlankError(config.value);
      if (blank) { message.value = blank; return false; }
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
    // A deep copy of the study's config, after it, selected. Its new id gives it no result, status, checked
    // state or tiles; syncTabs adds its empty tab.
    function copyStudy(target) {
      undoable(`copy study ${studyName(target)}`, () => {
        const studies = config.value.studies;
        const copy = JSON.parse(JSON.stringify(target));
        copy.id = newStudyId(new Set(studies.map((s) => s.id)));
        copy.name = copyName(target.name, studies.map((s) => s.name));
        studies.splice(studies.indexOf(target) + 1, 0, copy);
        selectedId.value = copy.id;
      });
    }
    // The Type select: replaces the study's analysis (see withAnalysisForType). A study with a result asks
    // first, since its result and tiles do not fit the new type; both are cleared and the tab is emptied.
    function changeType(target, event) {
      const type = event.target.value;
      if (type === target.type || !EDITABLE_TYPES.includes(type)) return;
      if (results[target.id] && !confirm(`Change '${studyName(target)}' to ${type}? Its result will be cleared and its tiles removed.`)) {
        event.target.value = target.type;
        return;
      }
      undoable(`change ${studyName(target)} to ${type}`, () => {
        delete results[target.id]; delete statuses[target.id];
        clearTab(layout.value, target.id);
        closeTypeNotices();
        withAnalysisForType(target, type, analysisMemory);
        if (type !== "ac") return;
        const invalid = invalidAcCurrents(target, netlist.value);
        if (invalid.length) invalidAcBanner.value = { studyId: target.id, probes: invalid };
        acHint.value = { studyId: target.id };
      });
    }
    function deleteInvalidAcProbes() {
      const banner = invalidAcBanner.value;
      if (!banner || !study.value || study.value.id !== banner.studyId) return;
      const drop = new Set(banner.probes.map((p) => String(p).toLowerCase()));
      undoable("delete invalid probes", () => {
        const list = editableProbes(study.value, "current");
        for (let i = list.length - 1; i >= 0; i--) if (drop.has(String(list[i]).toLowerCase())) list.splice(i, 1);
        invalidAcBanner.value = null;
      });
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
      undoable(`delete study ${studyName(target)}`, () => {
        const index = config.value.studies.indexOf(target);
        config.value.studies.splice(index, 1);
        checked.delete(target.id); delete statuses[target.id]; delete results[target.id];
        if (selectedId.value === target.id) {
          const next = config.value.studies[Math.min(index, config.value.studies.length - 1)];
          selectedId.value = next ? next.id : null;
        }
      });
    }
    function toggleChecked(id) { if (!checked.delete(id)) checked.add(id); }

    // Running brings the first study's tab forward as the run (or batch) starts, and never again
    // during it. Each run's tiles go to its own tab.
    // A single study's run returns once it has started: a sweep then runs in the background. A batch
    // (several ids) waits for each sweep to end before the next study, and skips studies already running.
    // With nominal, studies run once at their parameters even if they have a sweep. With fromAgent (a UI
    // action: the caller has checked the page may run) the config is not saved first and no dialog opens.
    async function runStudies(ids, { nominal = false, fromAgent = false } = {}) {
      if (running.value || !ids.length) return;
      running.value = true;
      warningDismissed.value = false;
      const generation = runGeneration;
      const path = selectedPath.value;
      const live = () => generation === runGeneration;
      const batch = ids.length > 1;
      selectedId.value = ids[0];
      try {
        if (!fromAgent && dirty.value && !(await save())) return;
        for (const id of ids) {
          if (!live()) return;
          if (statusOf(id) === "running") continue;
          const target = config.value.studies.find((s) => s.id === id);
          const swept = !nominal && !!target && isSwept(target);
          let force = false;
          if (swept) {
            const { total } = pointSummary(target.sweep);
            if (total !== null && total > POINT_LIMIT) {
              if (!fromAgent && !confirm(`'${studyName(target)}' sweeps ${total} points, more than ${POINT_LIMIT}. Run it anyway?`)) continue;
              force = true;
            }
          }
          if (target) addResultTiles(target, swept);
          const ranWith = target ? canonical(target) : "";
          statuses[id] = "running"; delete results[id];
          try {
            const outcome = await api("POST", "/api/projects/run", { path, study_id: id, ...(force ? { force } : {}), ...(nominal ? { nominal } : {}) });
            if (!live()) return;
            results[id] = { ...outcome, ranWith };
            if (outcome.status === "running" && outcome.sweep) {
              results[id].sweep = { ...outcome.sweep, state: "running", done: 0, failed: 0, results: [] };
              const following = followSweep(id, outcome.sweep.sweep_id, live);
              if (batch) await following;
            } else statuses[id] = outcome.status === "ok" ? "ok" : "error";
          } catch (error) {
            if (!live()) return;
            results[id] = { id, status: "error", error: error.message };
            statuses[id] = "error";
          }
        }
      } finally { if (live()) running.value = false; }
    }

    // The tiles a study's result goes to, added only when its tab has none: its waveform tiles (and,
    // for a sweep, its values tile) for tran and ac, its values tile otherwise.
    function addResultTiles(study, swept) {
      const id = study.id;
      if (WAVEFORM_TYPES.includes(study.type)) {
        if (!hasWaveformTiles(layout.value.trees[id], id)) addWaveformTiles(layout.value, id, probeItems(study));
        if (swept && !findTile(layout.value.trees[id], id)) addTile(layout.value, id);
      } else if (!findTile(layout.value.trees[id], id)) addTile(layout.value, id);
    }

    // Show the results the server still holds for this project's studies (after a reload, or on
    // reopening the project) as if they had just run; a sweep still running is followed again. A
    // study that has started running meanwhile, or is no longer in the config, is left alone.
    async function restoreResults() {
      const generation = runGeneration;
      const live = () => generation === runGeneration;
      let listed;
      try { listed = (await api("GET", "/api/projects/results" + query(selectedPath.value))).results; }
      catch (error) { if (live()) fail(error); return; }
      if (!live() || !config.value) return;
      for (const [id, entry] of Object.entries(listed || {})) {
        const loadedStudy = config.value.studies.find((s) => s.id === id);
        // A result kept from before the study's type changed does not belong to it.
        if (!loadedStudy || loadedStudy.type !== entry.study.type || results[id] || statusOf(id) === "running") continue;
        showResult(id, entry, live);
      }
    }

    // Show a latest-results entry for study `id` as if it had just run; a running sweep is followed.
    function showResult(id, { result, study, state, run_id }, live) {
      const swept = !!result.sweep;
      addResultTiles({ ...study, id }, swept);
      results[id] = { ...result, ranWith: canonical(study), result_id: run_id };
      if (swept) {
        results[id].sweep = { ...result.sweep, state: state || "running", done: 0, failed: 0, results: [] };
        if (results[id].sweep.state === "running") statuses[id] = "running";
        followSweep(id, result.sweep.sweep_id, live);  // one poll fills an ended sweep's points and status
      } else statuses[id] = result.status === "ok" ? "ok" : "error";
    }

    // Polls a running sweep, appending its finished points to results[id].sweep, until it ends.
    const SWEEP_POLL_MS = 500;
    async function followSweep(id, sweepId, live) {
      sweepsInFlight.set(id, sweepId);
      try {
        while (live() && sweepsInFlight.get(id) === sweepId) {
          const result = results[id];
          if (!result || !result.sweep || result.sweep.sweep_id !== sweepId) return;
          let progress;
          try { progress = await api("GET", `/api/sweeps/${sweepId}?since=${result.sweep.results.length}`); }
          catch (error) {
            if (!live() || results[id] !== result) return;
            result.status = "error"; result.error = error.message; result.sweep.state = "error"; statuses[id] = "error";
            return;
          }
          if (!live() || results[id] !== result) return;
          const { results: points, ...rest } = progress;
          Object.assign(result.sweep, rest);
          result.sweep.results.push(...points);
          if (progress.state !== "running") {
            result.status = progress.status;
            if (progress.error) result.error = progress.error;
            statuses[id] = progress.status === "ok" ? "ok" : "error";
            return;
          }
          await new Promise((resolve) => setTimeout(resolve, SWEEP_POLL_MS));
        }
      } finally { if (sweepsInFlight.get(id) === sweepId) sweepsInFlight.delete(id); }
    }
    // Cancel a running sweep: it stops after its current point; polling picks up the end.
    async function cancelSweep(id) {
      const result = results[id];
      if (!result || !result.sweep || result.sweep.state !== "running") return;
      result.sweep.cancelling = true;
      try { await api("POST", `/api/sweeps/${result.sweep.sweep_id}/cancel`); } catch (error) { fail(error); }
    }
    const isSweeping = (id) => statusOf(id) === "running" && !!(results[id] && results[id].sweep && results[id].sweep.state === "running");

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

    watch(config, observe, { deep: true });
    watch(panels, (value) => saveJSON(PANELS_KEY, value), { deep: true });
    watch(() => [...collapsedSections], (value) => saveJSON(SECTIONS_KEY, value));
    watch(layout, (value) => { if (layoutKey.value) saveJSON(layoutKey.value, value); }, { deep: true });
    // A tab per study: added, deleted, reloaded or edited outside the UI.
    watch(() => (config.value ? config.value.studies.map((s) => s.id).join("\u0000") : null), () => {
      if (config.value) syncTabs(layout.value, config.value.studies);
    });
    // Pickers and status follow the selected study's sheet.
    watch(studySheet, () => {
      if (!selectedPath.value) return;
      netlistStatus.value = null;
      checkNetlist();
      if (config.value) loadNetlist();
    });
    watch(selectedId, () => { closeTypeNotices(); sourceRowDrag.end(); copyPrompt.value = null; expandedSource.value = null; focusedSource.value = null; newSourceName.value = ""; cancelDescription(); });
    // --- Live sync: follow changes made by other tabs, the MCP server and other programs -------------
    // The server streams `config` and `result` events for the project this page shows (see sync.js for the
    // decisions); this page tells the server which project and version it holds and whether it has unsaved edits.
    const unsavedNow = () => dirty.value || editingDescription.value;
    let source = null, streamOpen = false, lastReport = null;
    let reconnectTimer = null, hiddenTimer = null, reportTimer = null, lostTimer = null;
    let reloading = false, reloadAgain = false, removedNoted = false;

    function reportState(force = false) {
      const state = pageState({
        project: selectedPath.value, version: config.value ? version.value : null,
        dirty: dirty.value, drafting: editingDescription.value, loading: !!projectLoad.value,
      });
      if (!force && (!streamOpen || sameState(state, lastReport))) return;
      lastReport = state;
      api("PUT", `/api/pages/${pageId}`, state).catch(() => { lastReport = null; });  // the next report repairs it
    }
    watch(() => [selectedPath.value, config.value ? version.value : null, unsavedNow(), !!projectLoad.value], () => reportState());

    // Reload the config after an outside change, keeping the selection, tabs, tiles, results and runs.
    function refreshConfig(loaded) {
      const before = config.value.studies;
      analysisMemory = {}; closeTypeNotices();
      config.value = loaded.config;
      if (!Array.isArray(config.value.studies)) config.value.studies = [];
      resetUndo();
      version.value = loaded.version;
      snapshot.value = JSON.stringify(loaded.config);
      conflict.value = false;
      removedNoted = false;
      const { drop } = keepOnReload(before, config.value.studies);
      const present = new Set(config.value.studies.map((s) => s.id));
      for (const id of drop) {
        checked.delete(id); delete statuses[id]; delete results[id]; sweepsInFlight.delete(id);
        if (present.has(id)) layout.value.trees[id] = null;  // its type changed: its tiles do not apply
      }
      if (!present.has(selectedId.value)) {
        // As loading does: the active tab's study while it is in the config, else the first.
        syncTabs(layout.value, config.value.studies);
        const active = activeTabOf(layout.value);
        selectedId.value = present.has(active) ? active : config.value.studies.length ? config.value.studies[0].id : null;
        if (selectedId.value) showTab(layout.value, selectedId.value);
      }
      loadNetlist();
    }

    async function reloadQuietly() {
      if (reloading) { reloadAgain = true; return; }
      reloading = true;
      try {
        do {
          reloadAgain = false;
          const path = selectedPath.value;
          const loaded = await api("GET", "/api/projects/config" + query(path));
          if (path !== selectedPath.value || !config.value || loaded.version === version.value) continue;
          if (unsavedNow()) { conflict.value = true; continue; }  // edits began while loading
          refreshConfig(loaded);
          showUndoMessage("Config reloaded: changed on disk");
        } while (reloadAgain);
      } catch (error) { fail(error); } finally { reloading = false; }
    }

    // A config created elsewhere (the MCP server, another page) for the project this page shows without one.
    let loadingCreated = false;
    async function loadCreated(path) {
      if (loadingCreated) return;
      loadingCreated = true;
      try {
        await refreshProjects();
        if (path === selectedPath.value && !config.value) await loadConfig();
      } catch (error) { fail(error); } finally { loadingCreated = false; }
    }

    function onConfig(event) {
      if (!config.value) {
        const path = selectedPath.value;
        if (configAction({ event, pageId, project: path, version: null, unsaved: false, loaded: false }) === "load") loadCreated(path);
        return;
      }
      const action = configAction({ event, pageId, project: selectedPath.value, version: version.value, unsaved: unsavedNow() });
      if (action === "reload") reloadQuietly();
      else if (action === "conflict") conflict.value = true;
      else if (action === "removed" && !removedNoted) {
        removedNoted = true;
        message.value = `${selectedPath.value.replace(/\.kicad_sch$/, ".json")} no longer exists on disk.`; messageKind.value = "error";
      }
    }

    // Show the entry for event.study when it is a new result for a study this page has.
    function applyResult(event, entry) {
      const id = event.study;
      const study = config.value && config.value.studies.find((s) => s.id === id);
      const shown = results[id];
      const action = resultAction({
        event, pageId, project: selectedPath.value, entry,
        shown: shown ? { run_id: shown.result_id } : null,
        studyType: study ? study.type : null, running: statusOf(id) === "running",
      });
      if (action !== "show") return;
      const generation = runGeneration;
      delete results[id]; delete statuses[id];
      showResult(id, entry, () => generation === runGeneration);
    }

    async function fetchResults() {
      const path = selectedPath.value;
      const listed = (await api("GET", "/api/projects/results" + query(path))).results || {};
      return path === selectedPath.value && config.value ? listed : null;
    }
    async function onResult(event) {
      if (!config.value || event.project !== selectedPath.value) return;
      try {
        const listed = await fetchResults();
        if (listed) applyResult(event, listed[event.study]);
      } catch { /* the next event or reconnect catches up */ }
    }

    // After a (re)connection, catch up on what happened while no stream was open.
    async function recheck() {
      if (!config.value) return;
      const path = selectedPath.value;
      try {
        let loaded = null;
        try { loaded = await api("GET", "/api/projects/config" + query(path)); }
        catch (error) { if (error.status !== 404) throw error; }
        if (path !== selectedPath.value || !config.value) return;
        onConfig({ project: path, version: loaded ? loaded.version : null, origin: null });
        const listed = await fetchResults();
        if (!listed) return;
        for (const [study, entry] of Object.entries(listed)) applyResult({ project: path, study, run_id: entry.run_id, origin: null }, entry);
      } catch { /* the next connection tries again */ }
    }

    function closeEvents() {
      streamOpen = false;
      if (source) { source.close(); source = null; }
    }
    // The server stopped, or another one answers here: stop reconnecting.
    function endConnection(state) {
      serverState.value = state;
      clearTimeout(reconnectTimer); reconnectTimer = null;
      clearTimeout(lostTimer); lostTimer = null;
      closeEvents();
    }
    // A stream that opens again: back on the same server, or on another one (a different root).
    async function onHello() {
      clearTimeout(lostTimer); lostTimer = null;
      let root = null;
      try { root = (await api("GET", "/api/info")).root; } catch { /* judged by the next connection */ }
      if (!rootPath.value && root) rootPath.value = root;
      if (root && !sameRoot(rootPath.value, root)) { serverRoot.value = root; endConnection("moved"); return; }
      if (serverState.value === "lost") serverState.value = "ok";
      streamOpen = true; reportState(true); recheck();
    }
    function connectEvents() {
      if (serverState.value === "stopped" || serverState.value === "moved") return;
      clearTimeout(reconnectTimer); reconnectTimer = null;
      closeEvents();
      const stream = source = new EventSource(`/api/events?page=${pageId}`);
      stream.addEventListener("hello", () => { if (source === stream) onHello(); });
      stream.addEventListener("stopped", () => { if (source === stream) endConnection("stopped"); });
      stream.addEventListener("config", (e) => onConfig(JSON.parse(e.data)));
      stream.addEventListener("result", (e) => onResult(JSON.parse(e.data)));
      stream.addEventListener("action", (e) => onAction(JSON.parse(e.data)));
      stream.addEventListener("state", (e) => onState(JSON.parse(e.data)));
      stream.addEventListener("error", () => {
        if (source !== stream) return;
        streamOpen = false;  // the browser retries by itself unless the server refused the stream
        if (serverState.value === "ok" && !lostTimer) lostTimer = setTimeout(() => { lostTimer = null; if (serverState.value === "ok") serverState.value = "lost"; }, LOST_AFTER_MS);
        if (stream.readyState === EventSource.CLOSED && source === stream) reconnectTimer = setTimeout(connectEvents, RECONNECT_MS);
      });
    }
    // A tab hidden for a while gives up its stream (browsers allow few per server) and keeps its record alive.
    function startHiddenTimer() {
      if (hiddenTimer) return;
      hiddenTimer = setTimeout(() => {
        clearTimeout(reconnectTimer); reconnectTimer = null; closeEvents();
        reportTimer = setInterval(() => reportState(true), HIDDEN_REPORT_MS);
      }, HIDDEN_CLOSE_MS);
    }
    document.addEventListener("visibilitychange", () => {
      if (visible()) {
        clearTimeout(hiddenTimer); clearInterval(reportTimer); hiddenTimer = reportTimer = null;
        if (!source) connectEvents();
      } else startHiddenTimer();
    });
    window.addEventListener("pagehide", () => { navigator.sendBeacon(`/api/pages/${pageId}/close`); });
    // Restored from the back/forward cache: the stream was closed while away and the server forgot the page.
    window.addEventListener("pageshow", (event) => { if (event.persisted && visible()) { lastReport = null; connectEvents(); } });

    // --- UI actions: one dispatcher for the page's controls and for an agent's requests (actions.js) ---
    const workspaceRef = ref(null);
    let catalogue = [];
    let loadingCatalogue = null;
    // The action catalogue, fetched once (and again after a failure, twice over); false when it is unavailable.
    function ensureCatalogue() {
      if (catalogue.length) return Promise.resolve(true);
      if (!loadingCatalogue) {
        loadingCatalogue = (async () => {
          for (let attempt = 0; attempt < 2; attempt++) {
            try {
              const response = await fetch("/actions.json");
              if (response.ok) { catalogue = (await response.json()).actions || []; if (catalogue.length) return true; }
            } catch { /* try again */ }
          }
          return false;
        })().finally(() => { loadingCatalogue = null; });
      }
      return loadingCatalogue;
    }
    ensureCatalogue();
    const actionContext = {
      get catalogue() { return catalogue; },
      get layout() { return layout.value; },
      get studies() { return config.value ? config.value.studies : []; },
      select(id) { selectedId.value = id; },
      selectedId: () => selectedId.value,
      statusOf, isSweeping, pointLimit: POINT_LIMIT,
      isRunning: () => running.value,
      unsaved: () => dirty.value || editingDescription.value,
      hasSweep: (id) => Boolean(results[id] && results[id].sweep),
      pointTotal: (target) => pointSummary(target.sweep).total,
      startRun(id, options) { runStudies([id], options); },
      cancelSweep,
      fit: (tileId) => { if (workspaceRef.value) workspaceRef.value.pressFit({ id: tileId }); },
      prepareTrace: (tile) => { if (workspaceRef.value) workspaceRef.value.prepareTrace(tile); },
      logUnavailable: (tile) => Boolean(workspaceRef.value && workspaceRef.value.logUnavailable(tile)),
    };
    // A control's action: the same code an agent's request runs. A refusal or failure is shown as any UI error.
    // `params` null means the control has nothing to do (e.g. an unreadable value was typed).
    async function act(name, target, params) {
      if (params === null) return;
      if (!catalogue.length && !(await ensureCatalogue())) { message.value = "action catalogue unavailable"; messageKind.value = "error"; return; }
      const result = await performAction(actionContext, name, target, params || {}, {});
      if (result.status !== "applied") { message.value = result.message || result.status; messageKind.value = "error"; }
    }
    const reply = (id, body) => api("POST", `/api/ui/replies/${id}`, body).catch(() => { /* the server stopped waiting */ });
    async function onAction(event) {
      await loadEnded();
      if (!config.value || event.project !== selectedPath.value) {
        const shows = !selectedPath.value ? "no project" : config.value ? selectedPath.value : `${selectedPath.value}, which has no config yet`;
        return reply(event.id, { status: "not_found", message: `this page shows ${shows}${event.project === selectedPath.value ? "" : `, not ${event.project}`}` });
      }
      if (!catalogue.length && !(await ensureCatalogue())) return reply(event.id, { status: "error", message: "action catalogue unavailable" });
      const result = await performAction(actionContext, event.action, event.study || event.tile, event.params || {}, { agent: true });
      return reply(event.id, result);
    }
    async function onState(event) {
      await loadEnded();
      const view = viewOf(config.value ? selectedPath.value : null, config.value, layout.value, statuses, selectedId.value, dirty.value || editingDescription.value);
      return reply(event.id, { status: "applied", view });
    }

    onMounted(async () => {
      connectEvents();
      if (!visible()) startHiddenTimer();
      try { const info = (await api("GET", "/api/info")).root; if (!rootPath.value) rootPath.value = info; } catch { /* layouts keyed without a root */ }
      await refreshProjects();
      // A `?project=` link (from `spiceanalyst ui`) opens that project, then leaves the address clean.
      const link = deepLinkTarget(window.location.search, projects.value);
      if (link.action !== "none") {
        window.history.replaceState(null, "", addressWithoutProject(window.location.pathname, window.location.search, window.location.hash));
        if (link.action === "open") { selectedPath.value = link.path; await openProject(); }
        else { message.value = `The project ${link.path} was not found under this server's root.`; messageKind.value = "error"; }
      }
      try { stimulusFunctions.value = await api("GET", "/api/stimulus/functions"); } catch (error) { fail(error); }
      try { simulatorChoices.value = (await api("GET", "/api/simulator")).compatibility; } catch (error) { fail(error); }
    });
    window.addEventListener("beforeunload", (event) => { if (dirty.value) { event.preventDefault(); event.returnValue = ""; } });

    return {
      collapsedSections, toggleSection, copyInto, analysisSummary, probesSummary, parametersSummary, sourcesSummary, sweepSummary: (st) => pointSummary(st.sweep), POINT_LIMIT,
      undoMessage, serverBanner, projects, selectedPath, config, netlist, selectedId, checked, statuses, results, running, conflict, message, messageKind, runWarning, warningDismissed,
      panels, dragging, copyPrompt, layout, stimulusFunctions, expandedSource, focusedSource, newSourceName, commitNewSource, leaveSource, sourceTable, sourceDrag, sourceRowDrag, moveSourceByKey, settingsOpen, simulatorChoices,
      netlistStatus, exporting, cliAvailable, cliChecking, needsExport, exportTitle, exportNetlist,
      sheetChoices, showSheetField, sheetMissing, sheetValue, setSheet, missingNets,
      current, dirty, study, editable, runnable, checkedRunnable, statusOf, STATUS_ICON, EDITABLE_TYPES, isRunnable, isSwept,
      refreshProjects, openProject, createConfig, reload, save, addStudy, addStudyFrom, copyStudy, changeType, deleteInvalidAcProbes, invalidAcBanner, showAcHint, deleteStudy, toggleChecked, runStudies, cancelSweep, isSweeping, startDrag, act, workspaceRef,
      editingDescription, descriptionDraft, descBox, openDescription, commitDescription, cancelDescription, studyName,
      PROBE_KINDS, probesOf,
      ...editors, ...simulatorEditor, parameterEditors: editors,
    };
  },
};

createApp(App).mount("#app");
