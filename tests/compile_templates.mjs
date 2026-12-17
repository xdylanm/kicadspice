// Compile every Vue component template in the web UI with the vendored Vue runtime compiler.
// Usage: node compile_templates.mjs <static dir>. Prints JSON: { templates: [{ file, name, line }], errors: [...] }.
// Templates are pulled from the source text (`template: \`...\``) rather than by importing the modules,
// because app.js mounts the app at import time; each literal is evaluated as plain JS so escapes resolve.
import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

const dir = process.argv[2];
const { compile } = await import(pathToFileURL(join(dir, "vendor", "vue.esm-browser.prod.js")).href);

// The browser build decodes entities through the DOM; Node has none, so decode the common ones here.
const NAMED = { amp: "&", lt: "<", gt: ">", quot: '"', apos: "'", nbsp: " ", times: "×", middot: "·",
  hellip: "…", mdash: "—", ndash: "–", larr: "←", rarr: "→", uarr: "↑", darr: "↓", deg: "°",
  plusmn: "±", micro: "µ", Omega: "Ω", ohm: "Ω", minus: "−", le: "≤", ge: "≥" };
const decodeEntities = (raw) => raw.replace(/&(#x[0-9a-f]+|#[0-9]+|[a-z][a-z0-9]*);/gi, (all, body) =>
  body[0] !== "#" ? (NAMED[body] ?? all) : String.fromCodePoint(body[1] === "x" || body[1] === "X" ? parseInt(body.slice(2), 16) : parseInt(body.slice(1), 10)));

const lineOf = (text, index) => text.slice(0, index).split("\n").length;

// The end of the template literal that opens at `start` (just past its backtick), skipping escapes.
function literalEnd(text, start) {
  for (let i = start; i < text.length; i++) {
    if (text[i] === "\\") i++;
    else if (text[i] === "`") return i;
  }
  return -1;
}

const templates = [], errors = [];
for (const file of readdirSync(dir).filter((f) => f.endsWith(".js")).sort()) {
  const text = readFileSync(join(dir, file), "utf8");
  for (const match of text.matchAll(/\btemplate:\s*`/g)) {
    const start = match.index + match[0].length;
    const line = lineOf(text, match.index);
    const before = text.slice(0, match.index);
    const name = [...before.matchAll(/^(?:export\s+)?const\s+(\w+)\s*=/gm)].at(-1)?.[1] ?? `${file}:${line}`;
    const where = { file, name, line };
    templates.push(where);
    const end = literalEnd(text, start);
    const raw = end < 0 ? null : text.slice(start, end);
    if (raw === null) { errors.push({ ...where, message: "unterminated template literal" }); continue; }
    if (raw.includes("${")) { errors.push({ ...where, message: "template interpolates ${...}; this check only handles static templates" }); continue; }
    const source = new Function(`return \`${raw}\`;`)();
    const report = (kind, e) => {
      const loc = e.loc ? e.loc.start : null;
      const at = loc ? `template line ${loc.line}, column ${loc.column}` : "";
      const excerpt = loc ? source.split("\n")[loc.line - 1]?.trim().slice(0, 160) : undefined;
      errors.push({ ...where, kind, code: e.code, message: e.message, at, excerpt });
    };
    try {
      // compile() is compileToFunction in the full build: it also builds the render function, so an
      // expression that is not valid JS throws a SyntaxError here, as it would in the browser.
      compile(source, { decodeEntities, onError: (e) => report("error", e), onWarn: (e) => report("warning", e) });
    } catch (e) {
      errors.push({ ...where, kind: "render function", message: `${e.name}: ${e.message}` });
    }
  }
}
console.log(JSON.stringify({ templates, errors }));
