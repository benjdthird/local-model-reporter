import type {
  BenchmarkCitation,
  BenchmarkSourceInfo,
  BenchmarkStatus,
  DeploymentTier,
  GovernanceRisk,
  HardwarePrecisionOption,
  LicenseTier,
  LineageType,
  ModelRecord,
} from "../types";

export interface Tone {
  label: string;
  /** Text / stroke colour */
  fg: string;
  /** Soft background */
  bg: string;
  /** Solid marker / chart fill */
  dot: string;
}

export const LINEAGE_ORDER: LineageType[] = ["native", "fine-tuned", "derivative", "abliterated"];

export const LINEAGE_META: Record<LineageType, Tone & { risk: string }> = {
  native: { label: "Native", fg: "#047857", bg: "#ecfdf5", dot: "#059669", risk: "Low risk" },
  "fine-tuned": { label: "Fine-Tuned", fg: "#b45309", bg: "#fffbeb", dot: "#d97706", risk: "Moderate" },
  derivative: { label: "Derivative", fg: "#3e5a85", bg: "#eef2f8", dot: "#4f6d9a", risk: "Elevated" },
  abliterated: { label: "Abliterated", fg: "#b91c1c", bg: "#fef2f2", dot: "#dc2626", risk: "Critical" },
};

export const RISK_META: Record<GovernanceRisk, Tone> = {
  low: { label: "Low", fg: "#047857", bg: "#ecfdf5", dot: "#059669" },
  moderate: { label: "Moderate", fg: "#b45309", bg: "#fffbeb", dot: "#d97706" },
  elevated: { label: "Elevated", fg: "#3e5a85", bg: "#eef2f8", dot: "#4f6d9a" },
  critical: { label: "Critical", fg: "#b91c1c", bg: "#fef2f2", dot: "#dc2626" },
};

export const LICENSE_ORDER: LicenseTier[] = ["permissive", "custom_open", "non_commercial", "unknown"];

export const LICENSE_META: Record<LicenseTier, Tone & { long: string }> = {
  permissive: { label: "Permissive", long: "Permissive (MIT/Apache)", fg: "#047857", bg: "#ecfdf5", dot: "#059669" },
  custom_open: { label: "Custom Open", long: "Custom Open", fg: "#b45309", bg: "#fffbeb", dot: "#d97706" },
  non_commercial: { label: "Non-Commercial", long: "Non-Commercial", fg: "#b91c1c", bg: "#fef2f2", dot: "#dc2626" },
  unknown: { label: "Unreviewed", long: "Unspecified / Review Card", fg: "#475569", bg: "#f1f5f9", dot: "#94a3b8" },
};

export const STATUS_META: Record<BenchmarkStatus, Tone & { long: string }> = {
  verified_3rd_party: {
    label: "3rd-party verified",
    long: "Directly benchmarked by an independent 3rd party.",
    fg: "#047857",
    bg: "#ecfdf5",
    dot: "#059669",
  },
  base_inherited_unverified: {
    label: "Base-inherited · unverified",
    long: "Scores shown belong to the base model. This variant was NOT directly benchmarked.",
    fg: "#b45309",
    bg: "#fffbeb",
    dot: "#d97706",
  },
  unbenchmarked: {
    label: "Unbenchmarked",
    long: "No independent 3rd-party benchmark exists for this model or its base.",
    fg: "#475569",
    bg: "#f1f5f9",
    dot: "#94a3b8",
  },
};

export const SOURCE_STATUS_META: Record<BenchmarkSourceInfo["status"], Tone> = {
  live: { label: "Live", fg: "#047857", bg: "#ecfdf5", dot: "#059669" },
  cached: { label: "Cached", fg: "#3e5a85", bg: "#eef2f8", dot: "#4f6d9a" },
  api_key_required: { label: "API key required", fg: "#b45309", bg: "#fffbeb", dot: "#d97706" },
  error: { label: "Error", fg: "#b91c1c", bg: "#fef2f2", dot: "#dc2626" },
};

export const TIER_ORDER: DeploymentTier[] = ["workstation", "single_gpu", "multi_gpu_node", "hgx_8gpu", "multi_node_cluster"];

export const TIER_META: Record<DeploymentTier, { label: string; short: string; blurb: string }> = {
  workstation: {
    label: "Workstation RTX 5090",
    short: "Workstation",
    blurb: "Desk-side or edge inference on a single 32GB consumer-class card. Prototyping, private copilots, low-concurrency teams.",
  },
  single_gpu: {
    label: "Single H100 / H200 / B200",
    short: "Single GPU",
    blurb: "One datacenter accelerator. Department-scale production for dense mid-size or sparse MoE models.",
  },
  multi_gpu_node: {
    label: "Multi-GPU 2x–4x H200",
    short: "Multi-GPU",
    blurb: "Tensor-parallel node for 100B–400B class weights with long-context KV cache headroom.",
  },
  hgx_8gpu: {
    label: "HGX 8x H200 / B200 Node",
    short: "HGX Node",
    blurb: "Full 8-GPU baseboard. Required for frontier-class trillion-parameter MoE releases at FP8.",
  },
  multi_node_cluster: {
    label: "Multi-Node Rack",
    short: "Rack",
    blurb: "Multiple HGX nodes or NVL72 rack slice. FP16 frontier serving; reserve for sovereign / residency mandates.",
  },
};

export const SEVERITY_META: Record<"info" | "warning" | "critical", Tone> = {
  info: { label: "Info", fg: "#3e5a85", bg: "#eef2f8", dot: "#4f6d9a" },
  warning: { label: "Warning", fg: "#b45309", bg: "#fffbeb", dot: "#d97706" },
  critical: { label: "Critical", fg: "#b91c1c", bg: "#fef2f2", dot: "#dc2626" },
};

export const ABLITERATED_CLARIFICATION =
  "Abliterated (often mistyped/dictated as “alliterated”) — refusal vectors orthogonally removed; Critical Risk.";

export function prodOption(m: ModelRecord): HardwarePrecisionOption | null {
  const opts = m.hardware.options;
  if (!opts.length) return null;
  return opts.find((o) => o.precision === m.hardware.recommended_production_precision) ?? opts[0];
}

export function countryLabel(c: string | null): string {
  return c && c.trim() ? c : "Unspecified";
}

export interface ProvenanceKind {
  key: string;
  label: string;
  short: string;
  match: (b: BenchmarkCitation) => boolean;
  format: (v: number) => string;
}

export const PROVENANCE_KINDS: ProvenanceKind[] = [
  {
    key: "eci",
    label: "Epoch ECI",
    short: "ECI",
    match: (b) => b.source_id === "epoch_ai" && b.metric_name === "ECI Score",
    format: (v) => v.toFixed(1),
  },
  {
    key: "elo",
    label: "LMArena Elo",
    short: "Elo",
    match: (b) => b.source_id === "lmarena",
    format: (v) => v.toFixed(0),
  },
  {
    key: "livebench",
    label: "LiveBench",
    short: "LiveBench",
    match: (b) => b.source_id === "livebench",
    format: (v) => v.toFixed(1),
  },
  {
    key: "gpqa",
    label: "GPQA",
    short: "GPQA",
    match: (b) => b.metric_name === "GPQA Diamond",
    format: (v) => `${v.toFixed(1)}%`,
  },
  {
    key: "swe",
    label: "SWE-bench",
    short: "SWE",
    match: (b) => b.metric_name.startsWith("SWE-bench"),
    format: (v) => `${v.toFixed(1)}%`,
  },
];

export function provenanceFor(m: ModelRecord): { kind: ProvenanceKind; cite: BenchmarkCitation }[] {
  const out: { kind: ProvenanceKind; cite: BenchmarkCitation }[] = [];
  for (const kind of PROVENANCE_KINDS) {
    // Prefer a direct citation over an inherited one.
    const cites = m.benchmarks.filter(kind.match);
    const cite = cites.find((c) => !c.is_inherited_from_base) ?? cites[0];
    if (cite) out.push({ kind, cite });
  }
  return out;
}

export const EXTERNAL_LINK_LABELS: Record<string, string> = {
  huggingface: "Hugging Face",
  openrouter: "OpenRouter",
  epoch_ai: "Epoch AI",
  lmarena: "LMArena",
  livebench: "LiveBench",
  model_card: "Model Card",
};
