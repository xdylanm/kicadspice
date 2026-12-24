// Live sync: pure decisions for what a page does with the server's events, and the state it reports.
// app.js owns the EventSource and the reactive state; nothing here touches the DOM or the network.

export const HIDDEN_CLOSE_MS = 30000;  // a tab hidden this long closes its stream
export const HIDDEN_REPORT_MS = 60000; // and reports its state this often meanwhile
export const RECONNECT_MS = 5000;      // a closed stream is re-created after this

const ID_CHARS = "abcdefghijklmnopqrstuvwxyz0123456789";

// A page id: 16 random characters, as the server's page-id pattern allows.
export function newPageId(random = globalThis.crypto) {
  const bytes = new Uint8Array(16);
  random.getRandomValues(bytes);
  return Array.from(bytes, (b) => ID_CHARS[b % ID_CHARS.length]).join("");
}

// What to do with a `config` event: "ignore" (not this project, this page's own save, or the version
// the page already holds), "removed" (the file is gone), "conflict" (unsaved edits: show the banner)
// or "reload" (no unsaved edits: reload quietly). A page showing a project with no config loaded
// (`loaded` false) answers "load" when the config now exists (created elsewhere), else "ignore".
export function configAction({ event, pageId, project, version, unsaved, loaded = true }) {
  if (!event || event.project !== project) return "ignore";
  if (event.origin && event.origin === pageId) return "ignore";
  if (!loaded) return event.version === null || event.version === undefined ? "ignore" : "load";
  if (event.version === version) return "ignore";
  if (event.version === null || event.version === undefined) return "removed";
  return unsaved ? "conflict" : "reload";
}

// What to do with a `result` event, given the entry the project's latest results hold for the study
// (`entry`), the result the page shows for it (`shown`), the study's type in the page's config
// (`studyType`, null when it is not there) and whether the page is running it: "ignore" or "show".
export function resultAction({ event, pageId, project, entry, shown, studyType, running }) {
  if (!event || event.project !== project) return "ignore";
  if (event.origin && event.origin === pageId) return "ignore";
  if (!entry || !studyType || running) return "ignore";
  if (!entry.study || entry.study.type !== studyType) return "ignore";
  if (entry.run_id !== event.run_id) return "ignore";  // replaced by a newer run, whose event follows
  if (shown && shown.run_id === entry.run_id) return "ignore";
  return "show";
}

// The studies whose results, statuses and checked state survive a quiet reload (same id and type),
// and those that lose them.
export function keepOnReload(oldStudies, newStudies) {
  const types = new Map(newStudies.map((s) => [s.id, s.type]));
  const keep = [], drop = [];
  for (const s of oldStudies) (types.get(s.id) === s.type ? keep : drop).push(s.id);
  return { keep, drop };
}

// The body a page reports with PUT /api/pages/<id>. A page showing a project with no config loaded
// reports the project with version null, so it is told when the config is created. A page still loading
// the project it opened reports none, so an action waiting for a page is not sent to it before it is ready.
export function pageState({ project, version, dirty, drafting, loading = false }) {
  if (loading) return { project: null, version: null, unsaved: false };
  const loaded = !!project && version !== null && version !== undefined;
  return { project: project || null, version: loaded ? version : null, unsaved: loaded && !!(dirty || drafting) };
}

export function sameState(a, b) {
  return !!a && !!b && a.project === b.project && a.version === b.version && a.unsaved === b.unsaved;
}

export const LOST_AFTER_MS = 5000;  // a stream broken this long (no `hello`) is a lost connection

// The project as `spiceanalyst ui` takes it from any folder: the page's server root (`home`) joined with the
// root-relative project path, with the root's separator and double quotes when it has a space; the
// relative path when the root is unknown, "<project>" with no project.
export function projectArgument(home, project) {
  if (!project) return "<project>";
  if (!home) return project;
  const sep = home.includes("\\") && !home.includes("/") ? "\\" : "/";
  const path = home.replace(/[\\/]+$/, "") + sep + project.split("/").join(sep);
  return /\s/.test(path) ? `"${path}"` : path;
}

const restartWith = (home, project) => `spiceanalyst ui ${projectArgument(home, project)} or the KiCad plugin button`;

// The banner text for the server state: "stopped" (the server said so), "lost" (the connection broke),
// "moved" (another server, serving `root`, now answers at this address); null for "ok" or an unknown state.
export function serverNotice({ state, unsaved = false, project = "", root = "", home = "" }) {
  const restart = restartWith(home, project);
  if (state === "stopped") {
    return unsaved
      ? `The spiceanalyst server has stopped. Your unsaved edits could not be saved and will be lost when this tab is closed. Start it again with ${restart}.`
      : `The spiceanalyst server has stopped and this tab can be closed. Saved study configs are kept in the project; run results shown here are not kept. Start it again with ${restart}.`;
  }
  if (state === "lost") {
    return `The connection to the spiceanalyst server was lost. This page keeps trying to reconnect. If the server is no longer running, start it again with ${restart}.`;
  }
  if (state === "moved") {
    return `This address now serves a different folder${root ? ` (${root})` : ""}. Reload this page to use that server.`;
  }
  return null;
}

// The server root this page loaded with against the one it now sees: false only when both are known and differ.
export function sameRoot(known, current) {
  return !known || !current || known === current;
}
