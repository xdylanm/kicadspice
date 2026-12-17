// Parameter autocomplete helpers (pure, no Vue): where the caret sits in a SPICE brace expression,
// which names match, and how a picked name is inserted. Used by the ExprInput component.

const NAME_CHAR = /[A-Za-z0-9_]/;
const PREFIX = /^[A-Za-z_][A-Za-z0-9_]*$/;

// The partial name at `caret` in `text` when it is inside an unclosed brace and a suggestion list
// applies: { start, end, prefix } (the name spans [start, end), the prefix is text[start, caret)); else null.
export function exprContext(text, caret) {
  text = String(text);
  let open = false;
  for (let i = caret - 1; i >= 0; i--) {
    if (text[i] === "{") { open = true; break; }
    if (text[i] === "}") break;
  }
  if (!open) return null;
  let start = caret;
  while (start > 0 && NAME_CHAR.test(text[start - 1])) start--;
  let end = caret;
  while (end < text.length && NAME_CHAR.test(text[end])) end++;
  const prefix = text.slice(start, caret);
  if (prefix === "" ? text[caret - 1] !== "{" : !PREFIX.test(prefix)) return null;
  return { start, end, prefix };
}

// The `{ name, value }` items whose name starts with `prefix` (case-insensitive), in order.
export function matchNames(names, prefix) {
  const p = String(prefix).toLowerCase();
  return names.filter((n) => n.name.toLowerCase().startsWith(p));
}

// `text` with the name at `ctx` replaced by `name`, and a closing brace added when none follows
// before the next `{` or the end; `caret` is right after the name.
export function insertName(text, ctx, name) {
  text = String(text);
  const head = text.slice(0, ctx.start) + name;
  let rest = text.slice(ctx.end);
  const close = rest.search(/[{}]/);
  if (close < 0 || rest[close] === "{") rest = "}" + rest;
  return { text: head + rest, caret: head.length };
}

// The names a study's expressions can use: its non-blank `.param` entries in order, then the
// netlist's `.param`s (`paramDefs`: name -> value) it does not define. Case-insensitive, one item
// per name spelled as first found; the value is the study's last entry's, else the netlist's.
// `exclude` leaves one name out (a `.param` entry's own).
export function paramsInScope(study, paramDefs, exclude) {
  const items = new Map();
  const add = (name, value, override) => {
    const key = name.toLowerCase();
    const item = items.get(key);
    if (!item) items.set(key, { name, value: value === undefined || value === null ? "" : String(value) });
    else if (override) item.value = value === undefined || value === null ? "" : String(value);
  };
  const entries = study && Array.isArray(study.parameters) ? study.parameters : [];
  for (const e of entries) {
    if (!e || typeof e !== "object" || "model" in e || "ref" in e || typeof e.param !== "string" || !e.param.trim()) continue;
    add(e.param.trim(), e.value, true);
  }
  for (const [name, value] of Object.entries(paramDefs || {})) add(name, value, false);
  const skip = typeof exclude === "string" ? exclude.trim().toLowerCase() : "";
  return [...items.entries()].filter(([key]) => key !== skip || !skip).map(([, item]) => item);
}
