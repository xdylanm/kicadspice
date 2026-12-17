// The config's undo/redo history and the edit coalescer. Pure (no Vue, no DOM): app.js owns the live
// instances. States are JSON strings of the whole config, so comparing them is string equality and
// nothing aliases the live config. `side` is page state kept with a step (results, tabs) and is
// carried opaquely.

// One linear history. `record` stores the state just before a change; `undo`/`redo` take the current
// state (and its side state) and return the step to apply, or null when there is none.
export function createHistory({ cap = 100 } = {}) {
  let undos = [];
  let redos = [];
  const push = (step) => { undos.push(step); if (undos.length > cap) undos.splice(0, undos.length - cap); };
  return {
    record({ label, before, side }) { push({ label, state: before, side }); redos = []; },
    undo(current, currentSide) {
      const step = undos.pop();
      if (!step) return null;
      redos.push({ label: step.label, state: current, side: currentSide });
      return step;
    },
    redo(current, currentSide) {
      const step = redos.pop();
      if (!step) return null;
      push({ label: step.label, state: current, side: currentSide });
      return step;
    },
    clear() { undos = []; redos = []; },
    canUndo: () => undos.length > 0,
    canRedo: () => redos.length > 0,
  };
}

const isNode = (v) => v !== null && typeof v === "object";
const parsed = (v) => (typeof v === "string" ? JSON.parse(v) : v);

function diff(a, b, path) {
  if (!isNode(a) || !isNode(b) || Array.isArray(a) !== Array.isArray(b)) return a === b ? null : path;
  const keys = Array.isArray(a)
    ? Array.from({ length: Math.max(a.length, b.length) }, (_, i) => i)
    : [...Object.keys(a), ...Object.keys(b).filter((k) => !(k in a))];
  for (const key of keys) {
    if (!(key in a) || !(key in b)) return [...path, key];
    const found = diff(a[key], b[key], [...path, key]);
    if (found) return found;
  }
  return null;
}

// The path (array of keys and indexes) to the first difference between two configs (objects or JSON
// strings), or null when they are equal. A key present in only one is the difference.
export function firstDiffPath(before, after) {
  return diff(parsed(before), parsed(after), []);
}

const STUDY_FIELDS = ["name", "description", "sheet"];
const ANALYSIS_KEYS = ["tstep", "tstop", "tstart", "uic", "variation", "points", "fstart", "fstop"];

// The label of an edit step: where the change was, not what it was.
export function editLabel(before, after) {
  const path = firstDiffPath(before, after);
  if (!path) return "edit config";
  const [top, index, field, key] = path;
  if (top === "studies" && path.length >= 2) {
    if (STUDY_FIELDS.includes(field)) return `edit ${field}`;
    if (field === "analysis" && ANALYSIS_KEYS.includes(key)) return `edit ${key}`;
    const study = ((parsed(after) || {}).studies || [])[index] || ((parsed(before) || {}).studies || [])[index];
    return `edit ${(study && study.name) || "Untitled"}`;
  }
  if (top === "simulator") return "edit settings";
  return "edit config";
}

// Edits coalesce by item: the first four keys of the changed path (a study's field, one parameter
// entry, one source, one analysis field ...).
export const editKey = (path) => path.slice(0, 4).join("\u0000");

// Coalesces observed config changes into edit steps. `observe(baseline, now, { field, side })` is called
// with the JSON of the config as of the last recorded step and the JSON now; a change to another item
// finishes the pending edit, which is returned to be recorded (or null). `take()` ends the pending edit
// and returns it as `{ label, before, after, side }`, or null when it nets to no change.
export function createEdits() {
  let pending = null;
  const finish = (p) => (p && p.after !== p.before
    ? { label: editLabel(parsed(p.before), parsed(p.after)), before: p.before, after: p.after, side: p.side }
    : null);
  return {
    pending: () => pending,
    observe(baseline, now, { field = false, side = () => undefined } = {}) {
      const last = pending ? pending.after : baseline;
      if (now === last) return null;
      const key = editKey(firstDiffPath(last, now) || []);
      let flushed = null;
      if (pending && pending.key !== key) { flushed = finish(pending); pending = null; }
      if (!pending) pending = { before: last, key, side: side() };
      pending.after = now;
      pending.field = field;
      if (pending.after === pending.before) pending = null;
      return flushed;
    },
    take() { const edit = finish(pending); pending = null; return edit; },
    drop() { pending = null; },
  };
}
