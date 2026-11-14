// A study's probes: `{ voltage: [nets], current: [entries] }`. The server shows older list-form
// probes in this form; either key may still be missing, so read them through these helpers.
export const PROBE_KINDS = ["voltage", "current"];
export const UNIT = { voltage: "V", current: "A" };

// The probes of one kind, without changing the study (an absent list reads as empty).
export function probesOf(study, kind) {
  const probes = study && study.probes;
  if (Array.isArray(probes)) return kind === "voltage" ? probes : [];
  return (probes && Array.isArray(probes[kind])) ? probes[kind] : [];
}

// The list to edit, created when missing; an older list form becomes the object form.
export function editableProbes(study, kind) {
  if (Array.isArray(study.probes)) study.probes = { voltage: study.probes, current: [] };
  if (!study.probes || typeof study.probes !== "object") study.probes = { voltage: [], current: [] };
  if (!Array.isArray(study.probes[kind])) study.probes[kind] = [];
  return study.probes[kind];
}

// Every probe as `{ probe, kind }`: voltages first, then currents, each in the study's order.
export const probeItems = (study) => PROBE_KINDS.flatMap((kind) => probesOf(study, kind).map((probe) => ({ probe, kind })));

// How a probe is shown and named in files: the net, or I(<entry>) for a current.
export const probeLabel = (probe, kind) => (kind === "current" ? `I(${probe})` : probe);
