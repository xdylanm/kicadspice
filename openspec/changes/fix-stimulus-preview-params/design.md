## Context

`preview_stimulus` (`src/kicadspice/preview.py`) validates the stimulus as a harness source. Then it writes a small netlist: one `.param p_<name>` per stimulus parameter (given, assumed or filled), the window and step params `p_w`, `kw`, `ks`, a `Vpreview` source and a resistor. It runs that netlist through ngspice. Nothing in it carries the study's `.param` entries or the netlist's `.param` lines. So a stimulus value such as `{offset}` is undefined, and ngspice fails on `.param p_vo={offset}` (#135).

The endpoint `/api/stimulus/preview` is global: it takes no project or study. In the browser, `usePreview` (`static/stimulus.js`) posts `{stimulus, DC, width}` and caches results by that body. The study page already knows the parameters in scope: app.js does `provide("exprNames", (exclude) => paramsInScope(study, paramDefs, exclude))`, which gives the study's `.param` entries, then the netlist's `param_defs` the study does not set, as `{name, value}` items.

I checked that ngspice 47 resolves a `.param` that refers to a later `.param`, so the order of the lines doesn't matter. When a name is missing, the ngspice log's first error is `Undefined parameter [offset]`, followed by `Formula() error` lines and cascades on the preview's own params.

## Goals / Non-Goals

**Goals:**
- A stimulus or DC that uses `.param` values in scope previews the same values the study would run with.
- An unrelated parameter can't break a preview.
- A missing parameter gives a plain message.

**Non-Goals:**
- `.func`, `.include` or `.lib` content in the preview. A parameter whose value needs one of those still fails, but only when the stimulus uses it.
- Previewing at a sweep point's value. A parameter a sweep varies previews at the study's own value: its `.param` entry, else the netlist's.
- Any change to the harness, `kicadspice run` or the MCP server.

## Decisions

**The client sends the values; the server stays project-free.** `PreviewBody` gains `params: dict[str, str] | None = None`, keyed by name. The other option was sending project and study ids, so the server would load the config and netlist itself. That would need the config's unsaved edits, which only the page has. The page also already computes this set for autocomplete. Pydantic rejects a non-object or non-string values with a 422, which is the "bad request" the spec asks for.

**Write only what is used.** Collect identifiers from the rendered source text (`render_function(stimulus, assume=True)` and `DC`) with a regex for SPICE names (`[A-Za-z_][A-Za-z0-9_]*`). Then follow the matching `params` values transitively. Match case-insensitively, keyed on `name.lower()`, with the first spelling kept. Write each reached entry as `.param <name>=<value>`. Identifiers that match no entry (numbers' suffixes, `sin`, `pi`) are ignored. Over-reach is harmless. The point is that unreachable entries are never written. Values are written as given; spaces inside a value (for example `{a + b}`) are fine. A value holding a newline would split the line, so it is rejected with a 422.

**Rename the preview's own params.** Today `p_<name>`, `p_tlast`, `p_w`, `kw` and `ks` could collide with a user's `p_vo` or `kw`. Use one reserved prefix, `kicadspice_preview_` (for example `kicadspice_preview_vo`, `kicadspice_preview_w`). If a user param starts with that prefix, the endpoint rejects it with a 422 naming it. That is simpler than renaming around it.

**Plain undefined-parameter message.** When ngspice fails, scan the log for the first `Undefined parameter [name]` whose name doesn't start with the reserved prefix. If found, raise `PreviewError("Parameter '<name>' is not defined in this study or its netlist.")`, using the spelling from the stimulus or params when the lowercase name matches one. Otherwise keep `_first_error`. The existing `test_stimulus_preview` assertion that `{nope}` gives an error mentioning "ngspice" changes to this message.

**Browser.** `usePreview` injects `exprNames` (a default of `() => []` when no provider exists) and builds `params` from `exprNames()` as `{name: value}`, skipping blank values. The body, which is also the cache key, includes `params`. So an edit to a parameter in scope re-keys every preview and refreshes it after the debounce, and returning to an earlier value hits the cache. Previews whose stimulus uses no parameters also re-fetch on such an edit. That costs one small ngspice run each, and the cache absorbs repeats. Filtering on the client too would duplicate the server's rule, so it isn't done.

## Risks / Trade-offs

- [The identifier scan over-matches] → It only adds entries that exist in `params`. A false hit can only add a param that is defined anyway, and it is harmless unless its value can't be evaluated. Accepted.
- [Every param edit re-fetches all sparklines on the page] → They are debounced and cached, and each run is under a second.
- [Read-only study views have no `exprNames` provider] → The injected default sends no params, which is today's behaviour. If the provider covers them, they work too.
