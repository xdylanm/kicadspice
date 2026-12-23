// Stimulus helpers for the harness source editor: the one-line SPICE summary, PWL file parsing,
// and the preview components (a sparkline per row and a larger preview in the open editor), both
// fed by /api/stimulus/preview through one shared, size-limited cache.
import { ref, watch, onBeforeUnmount, computed, inject } from "./vendor/vue.esm-browser.prod.js";
import { siFormat } from "./plot.js";

// --- summary ---

// The positional arguments as the harness writes them: up to the last one set, gaps as their fill.
function functionArgs(fn, stimulus) {
  if (fn.points) return (stimulus.points || []).flat().map(String);
  const params = stimulus.params || {};
  const positional = fn.params.filter((p) => !p.named);
  let last = -1;
  positional.forEach((p, i) => { if (p.name in params) last = i; });
  return positional.slice(0, last + 1).map((p) => (p.name in params ? String(params[p.name]) : (p.fill ?? "?")));
}
function namedArgs(fn, stimulus) {
  const params = stimulus.params || {};
  return fn.params.filter((p) => p.named && p.name in params).map((p) => `${p.name}=${params[p.name]}`);
}

// "PULSE(0 3.3 1u …)": at most `keep` arguments, then an ellipsis; `keep` Infinity gives the full text.
export function stimulusSummary(fn, stimulus, keep = 3) {
  if (!stimulus) return "";
  if (!fn) return stimulus.type ? String(stimulus.type) : "?";
  const args = functionArgs(fn, stimulus);
  const shown = args.length > keep + 1 ? [...args.slice(0, keep), "…"] : args;
  const named = keep === Infinity ? namedArgs(fn, stimulus) : [];
  return `${fn.name}(${shown.join(" ")})${named.length ? " " + named.join(" ") : ""}`;
}

// --- PWL import ---

export const MAX_PWL_POINTS = 10000;
const isPlainNumber = (text) => text.trim() !== "" && Number.isFinite(Number(text));

// Two columns per line (whitespace, comma or semicolon); blank and *, #, ; comment lines skipped;
// a first data line that is not two plain numbers is a header. Fields are kept as written.
export function parsePwlText(text) {
  const points = [];
  let first = true;
  const lines = text.split(/\r?\n/);
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i].trim();
    if (!line || /^[*#;]/.test(line)) continue;
    const fields = line.split(/[\s,;]+/).filter((f) => f !== "");
    if (first) {
      first = false;
      if (!(fields.length === 2 && fields.every(isPlainNumber))) continue; // a header such as "time,v"
    }
    if (fields.length !== 2) return { error: `Line ${i + 1} does not have two fields (time and value).`, line: i + 1 };
    points.push([fields[0], fields[1]]);
    if (points.length > MAX_PWL_POINTS) return { error: `The file has more than ${MAX_PWL_POINTS} points.` };
  }
  if (!points.length) return { error: "The file has no points." };
  return { points };
}

// --- preview data ---

const CACHE_LIMIT = 64;
const DEBOUNCE_MS = 400;
const cache = new Map(); // key -> { data } | { error }

function remember(key, entry) {
  cache.delete(key);
  cache.set(key, entry);
  while (cache.size > CACHE_LIMIT) cache.delete(cache.keys().next().value);
}

async function fetchPreview(body, signal) {
  const response = await fetch("/api/stimulus/preview", {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), signal,
  });
  let data = null;
  try { data = await response.json(); } catch { /* non-JSON body */ }
  if (!response.ok) throw new Error((data && (data.error || JSON.stringify(data.detail))) || `${response.status} ${response.statusText}`);
  return data;
}

// The `.param` values in scope as the request's `params` ({ name: value }); blank values are skipped.
export function previewParams(items) {
  const params = {};
  for (const { name, value } of items || []) {
    if (name && String(value ?? "").trim() !== "") params[name] = String(value);
  }
  return params;
}

// The request body for a preview, which is also its cache key.
export function previewKey(stimulus, dc, width, items) {
  if (!stimulus) return "";
  return JSON.stringify({ stimulus, DC: dc ?? null, width, params: previewParams(items) });
}

// The preview of `stimulus` with `dc` at `width` px: { data, error, loading }. A changed stimulus
// is fetched once edits pause; a newer edit aborts the outstanding request.
function usePreview(props, width) {
  const state = ref({ data: null, error: "", loading: false });
  let timer = null;
  let controller = null;
  const exprNames = inject("exprNames", () => () => [], true);
  const key = computed(() => previewKey(props.stimulus, props.dc, width, exprNames()));

  function cancel() {
    clearTimeout(timer);
    if (controller) controller.abort();
    controller = null;
  }
  async function load(k) {
    cancel();
    const body = JSON.parse(k);
    controller = new AbortController();
    const mine = controller;
    state.value = { ...state.value, loading: true };
    try {
      const data = await fetchPreview(body, mine.signal);
      remember(k, { data });
    } catch (error) {
      if (mine.signal.aborted) return;
      remember(k, { error: error.message || String(error) });
    }
    if (key.value === k) show(k);
  }
  function show(k) {
    const entry = cache.get(k);
    state.value = { data: entry.data || null, error: entry.error || "", loading: false };
  }
  watch(key, (k, previous) => {
    cancel();
    if (!k) { state.value = { data: null, error: "", loading: false }; return; }
    if (cache.has(k)) { show(k); return; }
    if (previous === undefined) load(k); // first show: no edit to wait for
    else { state.value = { ...state.value, loading: true }; timer = setTimeout(() => load(k), DEBOUNCE_MS); }
  }, { immediate: true });
  onBeforeUnmount(cancel);
  return state;
}

// SVG polyline points for `data` in a w×h box (values normalised to their min..max).
function polyline(data, w, h, pad = 1) {
  const { time, values } = data;
  if (!time || time.length < 2) return "";
  const t0 = time[0], t1 = time[time.length - 1];
  let lo = Math.min(...values), hi = Math.max(...values);
  if (hi - lo < 1e-30) { lo -= 1; hi += 1; }
  const x = (t) => ((t - t0) / (t1 - t0 || 1)) * w;
  const y = (v) => pad + (1 - (v - lo) / (hi - lo)) * (h - 2 * pad);
  return time.map((t, i) => `${x(t).toFixed(1)},${y(values[i]).toFixed(1)}`).join(" ");
}

const previewProps = { stimulus: Object, dc: [String, Number] };

export const StimulusSparkline = {
  props: previewProps,
  setup(props) {
    const state = usePreview(props, 96);
    const points = computed(() => (state.value.data ? polyline(state.value.data, 96, 20) : ""));
    const title = computed(() => (state.value.error ? `Preview failed: ${state.value.error}` : "Stimulus preview"));
    return { state, points, title };
  },
  template: `
    <svg class="sparkline" :class="{ failed: !!state.error, loading: state.loading }" viewBox="0 0 96 20" width="96" height="20"
         role="img" :aria-label="title"><title>{{ title }}</title>
      <polyline v-if="points && !state.error" :points="points" />
    </svg>`,
};

export const StimulusPreview = {
  props: previewProps,
  setup(props) {
    const state = usePreview(props, 320);
    const points = computed(() => (state.value.data ? polyline(state.value.data, 320, 72, 4) : ""));
    const span = computed(() => (state.value.data ? `${siFormat(state.value.data.t0, "s", 3)} – ${siFormat(state.value.data.t1, "s", 3)}` : ""));
    const range = computed(() => {
      const data = state.value.data;
      if (!data) return { min: "", max: "" };
      return { min: siFormat(Math.min(...data.values), "V", 4), max: siFormat(Math.max(...data.values), "V", 4) };
    });
    return { state, points, span, range };
  },
  template: `
    <div class="stim-preview" :class="{ loading: state.loading }">
      <div v-if="state.error" class="preview-error">{{ state.error }}</div>
      <template v-else>
        <svg viewBox="0 0 320 72" preserveAspectRatio="none" role="img" aria-label="Stimulus preview">
          <polyline v-if="points" :points="points" vector-effect="non-scaling-stroke" />
        </svg>
        <div class="preview-labels">
          <span>{{ span }}</span>
          <span v-if="state.data && state.data.random" class="badge">random sample</span>
          <span class="spacer"></span>
          <span v-if="state.data">min {{ range.min }} · max {{ range.max }}</span>
        </div>
      </template>
    </div>`,
};
