// UI actions: the page's one dispatcher for what a control (or an agent, through the server) asks the
// page to do, and the report of what the page shows. The catalogue is actions.json; each of its
// actions has exactly one handler here. Handlers act on the layout model and call the page's own
// functions through `ctx`; they never touch the config or its undo history.
//
// ctx = { catalogue: [entry, ...], layout, studies: [study], select(id), selectedId(), statusOf(id),
//         isRunning() (a study or batch is running), unsaved(), isSweeping(id), hasSweep(id) (an op
//         study's latest result is a sweep), pointTotal(study) (sweep points or null), pointLimit,
//         startRun(id, { nominal, force }), cancelSweep(id), fit(tileId), prepareTrace(tile) (before a
//         trace is added), logUnavailable(tile) }
// A reply is { status: "applied" | "not_found" | "refused" | "error", message?, tile? }.

import { probeItems, probeLabel } from "./probes.js";
import { activeAxes } from "./sweep.js";
import {
  acSettings, addTile, addTrace, addWaveformTiles, allPanes, allTiles, areaOf, closeTile, findTile,
  isAcStudy, removeTrace, showTab, tileNameOf, tileHasTrace, traceKey,
} from "./workspace.js";

const reply = (status, message, extra) => ({ status, ...(message ? { message } : {}), ...(extra || {}) });
const applied = (message, extra) => reply("applied", message, extra);
const notFound = (message) => reply("not_found", message);
const refused = (message) => reply("refused", message);

const sameName = (a, b) => String(a).toLowerCase() === String(b).toLowerCase();
const studyOf = (ctx, id) => ctx.studies.find((s) => s.id === id) || null;

// The tile with id `id` in the layout, or null.
export function findTileById(layout, id) {
  for (const root of Object.values(layout.trees)) {
    const tile = root ? allTiles(root).find((t) => t.id === id) : null;
    if (tile) return tile;
  }
  return null;
}
// The tile's place: { tile, area, index, root, study }, or null.
class Missing extends Error {}
// Like locate, but a tile that is not there ends the action with not_found.
function here(ctx, id) {
  const found = locate(ctx, id);
  if (!found) throw new Missing(`no tile ${id}`);
  return found;
}
function locate(ctx, id) {
  for (const study of Object.keys(ctx.layout.trees)) {
    const root = ctx.layout.trees[study];
    if (!root) continue;
    const area = areaOf(root, id);
    if (area) {
      const index = area.tiles.findIndex((t) => t.id === id);
      return { tile: area.tiles[index], area, index, root, study: studyOf(ctx, area.tiles[index].study) };
    }
  }
  return null;
}

// The catalogue entry's own requirements on its target (a tile of the wrong kind, a study of the wrong
// type, a target that does not exist): a reply when it is not met, else null.
export function checkTarget(entry, ctx, target) {
  if (entry.target === "workspace") return null;
  if (entry.target === "study") {
    const study = studyOf(ctx, target);
    if (!study) return notFound(`no study ${target}`);
    if (entry.study_types && !entry.study_types.includes(study.type)) {
      return refused(`${entry.name} needs a study of type ${entry.study_types.join(" or ")}; ${study.name || study.id} is ${study.type}`);
    }
    return null;
  }
  const found = locate(ctx, target);
  if (!found) return notFound(`no tile ${target}`);
  if (entry.tile_kind && found.tile.kind !== entry.tile_kind) {
    return refused(`${entry.name} needs a ${entry.tile_kind} tile; ${target} is a ${found.tile.kind} tile`);
  }
  const type = found.study && found.study.type;
  if (entry.study_types && !entry.study_types.includes(type)) {
    return refused(`${entry.name} needs a tile of a ${entry.study_types.join(" or ")} study; ${target} belongs to a ${type || "removed"} study`);
  }
  return null;
}

const kindOf = (value) => (value === "current" ? "current" : "voltage");

// The study's own spelling of a probe (matched ignoring case), or null.
function studyProbe(study, probe, kind) {
  const found = probeItems(study).find((p) => p.kind === kind && sameName(p.probe, probe));
  return found ? found.probe : null;
}

// --- layout handlers: (ctx, target, params, found) -> reply --------------------------------------------

function selectStudy(ctx, id) {
  ctx.select(id);
  showTab(ctx.layout, id);
  return applied();
}

function addTileAction(ctx, id, params) {
  const study = studyOf(ctx, id);
  const kind = params.kind || "waveform";
  const traces = params.traces || [];
  const root = ctx.layout.trees[id];
  const swept = activeAxes(study.sweep).length > 0;
  const show = () => { ctx.select(id); showTab(ctx.layout, id); };
  if (kind === "values") {
    if (traces.length) return refused("a values tile takes no traces");
    const existing = findTile(root, id);
    if (existing) { show(); return applied(`${study.name || id} already has a values tile`, { tile: existing.id }); }
    if (study.type !== "op" && !(["tran", "ac"].includes(study.type) && swept)) {
      return refused(`${study.name || id} (${study.type}) has no values tile to show${["tran", "ac"].includes(study.type) ? " unless it sweeps" : ""}`);
    }
    const tile = addTile(ctx.layout, id);
    show();
    return applied(null, { tile: tile.id });
  }
  if (!traces.length) return refused("a waveform tile needs at least one trace");
  if (!["op", "tran", "ac"].includes(study.type)) return refused(`${study.name || id} (${study.type}) has no waveforms`);
  if (study.type === "op" && !swept && !ctx.hasSweep(id)) {
    return refused(`${study.name || id} is an operating point study without a sweep, so it has no waveform to plot`);
  }
  const items = [];
  for (const trace of traces) {
    const wantKind = kindOf(trace.kind);
    const probe = studyProbe(study, trace.probe, wantKind);
    if (probe === null) return notFound(`${study.name || id} has no ${wantKind} probe ${trace.probe}`);
    items.push({ probe, kind: wantKind });
  }
  if (isAcStudy(study) && new Set(items.map((i) => i.kind)).size > 1) {
    return refused("an ac tile plots voltages or currents, not both");
  }
  const [tile] = addWaveformTiles(ctx.layout, id, [items[0]]);
  for (const { probe, kind: k } of items.slice(1)) addTrace(tile, probe, k);
  show();
  return applied(null, { tile: tile.id });
}

function closeTileAction(ctx, id) {
  const { area, index, root, tile } = here(ctx, id);
  ctx.layout.trees[tile.study] = closeTile(root, area, index);
  return applied();
}

function traceOf(found, params) {
  const kind = kindOf(params.kind);
  const index = found.tile.traces.findIndex((t) => t.kind === kind && sameName(t.probe, params.probe));
  return { kind, index };
}

function addTraceAction(ctx, id, params) {
  const found = here(ctx, id);
  const kind = kindOf(params.kind);
  const study = found.study;
  const probe = study ? studyProbe(study, params.probe, kind) : null;
  if (probe === null) return notFound(`${study ? study.name || study.id : "the study"} has no ${kind} probe ${params.probe}`);
  if (isAcStudy(study) && found.tile.traces.length && found.tile.traces[0].kind !== kind) {
    return refused(`an ac tile plots ${found.tile.traces[0].kind} traces only`);
  }
  if (tileHasTrace(found.tile, probe, kind)) return applied(`${probeLabel(probe, kind)} is already on the tile`);
  if (ctx.prepareTrace) ctx.prepareTrace(found.tile);
  addTrace(found.tile, probe, kind);
  return applied();
}

function removeTraceAction(ctx, id, params) {
  const found = here(ctx, id);
  const { kind, index } = traceOf(found, params);
  if (index < 0) return notFound(`tile ${id} has no ${kind} trace ${params.probe}`);
  if (removeTrace(found.tile, index)) return applied();
  ctx.layout.trees[found.tile.study] = closeTile(found.root, found.area, found.index);
  return applied("that was the tile's last trace, so the tile is closed");
}

function setHidden(hidden) {
  return (ctx, id, params) => {
    const found = here(ctx, id);
    const { kind, index } = traceOf(found, params);
    if (index < 0) return notFound(`tile ${id} has no ${kind} trace ${params.probe}`);
    const trace = found.tile.traces[index];
    if (Boolean(trace.hidden) === hidden) return applied(`the trace is already ${hidden ? "hidden" : "shown"}`);
    trace.hidden = hidden;
    return applied();
  };
}

function showAcParts(ctx, id, params) {
  const found = here(ctx, id);
  let traces = found.tile.traces;
  if (params.probe !== undefined) {
    const { kind, index } = traceOf(found, params);
    if (index < 0) return notFound(`tile ${id} has no ${kind} trace ${params.probe}`);
    traces = [traces[index]];
  }
  let changed = false;
  for (const trace of traces) {
    for (const [param, key] of [["magnitude", "showMag"], ["phase", "showPhase"]]) {
      if (params[param] === undefined) continue;
      if ((trace[key] !== false) === params[param]) continue;
      if (params[param]) delete trace[key]; else trace[key] = false;
      changed = true;
    }
  }
  return applied(changed ? null : "already as requested");
}

function setAcUnits(ctx, id, params) {
  const found = here(ctx, id);
  const next = { ...(found.tile.ac || {}) };
  if (params.magnitude !== undefined) next.mag = params.magnitude;
  if (params.reference_ohms !== undefined) next.r = params.reference_ohms;
  if (params.phase !== undefined) next.phase = params.phase;
  found.tile.ac = next;
  return applied();
}

function setXScale(ctx, id, params) {
  const found = here(ctx, id);
  if (params.scale === "log" && ctx.logUnavailable && ctx.logUnavailable(found.tile)) {
    return refused("a logarithmic frequency axis needs a sweep that starts above 0 Hz");
  }
  found.tile.ac = { ...(found.tile.ac || {}), xscale: params.scale };
  return applied();
}

function fit(ctx, id) {
  ctx.fit(id);
  return applied();
}

// --- run actions ------------------------------------------------------------------------------------------

// Checks only an agent's run needs: the page never saves for it and never asks.
function runBlock(ctx, id) {
  if (ctx.unsaved()) return "the page has unsaved edits (an action never saves the config)";
  if (ctx.isRunning()) return "the page is already running a study or a batch";
  if (ctx.statusOf(id) === "running") return "the study is already running";
  return null;
}

function runAction(sweep) {
  return (ctx, id, params, opts) => {
    const study = studyOf(ctx, id);
    const swept = activeAxes(study.sweep).length > 0;
    let force = false;
    if (opts.agent) {
      const block = runBlock(ctx, id);
      if (block) return refused(block);
    }
    if (sweep) {
      if (!swept) return refused(`${study.name || id} has no sweep`);
      const total = ctx.pointTotal(study);
      if (opts.agent && total !== null && total > ctx.pointLimit) {
        if (!params.force) return refused(`${study.name || id} sweeps ${total} points, more than ${ctx.pointLimit}; ask again with force true to run it anyway`);
        force = true;
      }
    }
    ctx.startRun(id, { nominal: !sweep, force, fromAgent: Boolean(opts.agent) });
    return applied();
  };
}

function cancelAction(ctx, id, params, opts) {
  if (!ctx.isSweeping(id)) return refused("the study has no running sweep");
  ctx.cancelSweep(id);
  return applied();
}

export const HANDLERS = {
  select_study: selectStudy,
  add_tile: addTileAction,
  close_tile: closeTileAction,
  add_trace: addTraceAction,
  remove_trace: removeTraceAction,
  show_trace: setHidden(false),
  hide_trace: setHidden(true),
  show_ac_parts: showAcParts,
  set_ac_units: setAcUnits,
  set_x_scale: setXScale,
  fit,
  run: runAction(false),
  run_sweep: runAction(true),
  cancel: cancelAction,
};

// Carry out action `name` on `target` (a study id or tile id, as the catalogue entry says) with `params`.
// opts.agent: the request came from an agent (a run is then refused rather than saving first or asking).
export async function performAction(ctx, name, target, params = {}, opts = {}) {
  const handler = HANDLERS[name];
  if (!handler) return reply("error", `unknown action ${name}`);
  const entry = (ctx.catalogue || []).find((e) => e.name === name);
  if (!entry) return reply("error", "action catalogue unavailable");
  try {
    const problem = checkTarget(entry, ctx, target);
    if (problem) return problem;
    return handler(ctx, target, params || {}, opts);
  } catch (error) {
    if (error instanceof Missing) return notFound(error.message);
    return reply("error", error && error.message ? error.message : String(error));
  }
}

// --- the view report --------------------------------------------------------------------------------------

// What the page shows, as POST /api/ui/state reports it (see the ui-actions spec).
export function viewOf(project, config, layout, statuses, selectedId, unsaved) {
  const studies = (config && config.studies) || [];
  const byId = new Map(studies.map((s) => [s.id, s]));
  const status = (id) => statuses[id] || "idle";
  const tiles = [];
  for (const pane of allPanes(layout.panes)) {
    for (const id of pane.tabs) {
      const study = byId.get(id);
      for (const tile of allTiles(layout.trees[id] || { type: "area", tiles: [] })) {
        const ac = isAcStudy(study) && tile.kind === "waveform" ? acSettings(tile, study) : null;
        const entry = { id: tile.id, kind: tile.kind, study: tile.study, title: tileNameOf(tile, study), traces: null, ac: null };
        if (tile.kind === "waveform") {
          entry.traces = tile.traces.map((t) => ({
            probe: t.probe, kind: t.kind, shown: !t.hidden,
            ...(ac ? { magnitude: t.showMag !== false, phase: t.showPhase !== false } : {}),
          }));
        }
        if (ac) entry.ac = { magnitude: ac.mag, reference_ohms: ac.r, phase: ac.phase, x_scale: ac.xscale };
        tiles.push(entry);
      }
    }
  }
  return {
    project,
    selected_study: selectedId || null,
    unsaved: Boolean(unsaved),
    studies: studies.map((s) => ({ id: s.id, name: s.name || "Untitled", type: s.type, status: status(s.id) })),
    panes: allPanes(layout.panes).map((p) => ({ id: p.id, tabs: [...p.tabs], active: p.active })),
    active_pane: layout.activePane || null,
    tiles,
  };
}
