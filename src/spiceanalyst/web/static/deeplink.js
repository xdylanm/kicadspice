// The `?project=<root-relative schematic>` link that `spiceanalyst ui` opens the page with.

/** What to do for a page address's query string, given the listed projects ({ path, ... }). */
export function deepLinkTarget(search, projects) {
  const path = new URLSearchParams(search).get("project");
  if (!path) return { action: "none" };
  return projects.some((p) => p.path === path) ? { action: "open", path } : { action: "missing", path };
}

/** The address without its `project` parameter (path, other parameters and hash kept). */
export function addressWithoutProject(pathname, search, hash) {
  const params = new URLSearchParams(search);
  params.delete("project");
  const query = params.toString();
  return pathname + (query ? "?" + query : "") + (hash || "");
}
