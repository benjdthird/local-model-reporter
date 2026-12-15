import type {
  BotAskResponse,
  BotLlmInfo,
  BotStatusResponse,
  MarketReport,
  RefreshTier,
  ScheduleConfig,
  ScheduleUpdateRequest,
  SnapshotSummary,
  VerifiedXSignal,
  VerifyPostRequest,
  XRadarConfig,
  XRadarConfigUpdate,
} from "./types";

export const API = {
  latest: "/api/report/latest",
  history: "/api/report/history",
  snapshot: (id: string) => `/api/report/snapshots/${encodeURIComponent(id)}`,
  status: "/api/bot/status",
  botLlm: "/api/bot/llm",
  botAsk: "/api/bot/ask",
  xConfig: "/api/x-radar/config",
  xScan: "/api/x-radar/scan",
  xVerifyPost: "/api/x-radar/verify-post",
  refresh: (tier: RefreshTier) => `/api/bot/refresh?tier=${tier}`,
  schedule: "/api/schedule",
  exportMarkdown: "/api/report/export/markdown",
  exportCsv: "/api/report/export/csv",
  staticSnapshot: "/latest-report.json",
} as const;

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    ...init,
    headers: { Accept: "application/json", ...(init?.headers ?? {}) },
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = (await res.json()) as { detail?: unknown };
      if (typeof body.detail === "string") detail = body.detail;
    } catch {
      /* non-JSON error body */
    }
    throw new ApiError(detail || `HTTP ${res.status}`, res.status);
  }
  const type = res.headers.get("content-type") ?? "";
  // Static hosts with SPA fallback answer /api/* with index.html; treat that as "backend offline".
  if (!type.includes("json")) throw new ApiError("Unexpected non-JSON response", res.status);
  return (await res.json()) as T;
}

function isReport(value: unknown): value is MarketReport {
  return (
    typeof value === "object" &&
    value !== null &&
    "report_id" in value &&
    Array.isArray((value as { models?: unknown }).models)
  );
}

/** Loads the live report from FastAPI, falling back to the bundled static snapshot. */
export async function loadLatestReport(): Promise<{ report: MarketReport; mode: "live" | "static" }> {
  try {
    const report = await requestJson<MarketReport>(API.latest);
    if (isReport(report)) return { report, mode: "live" };
  } catch {
    /* fall through to static snapshot */
  }
  const report = await requestJson<MarketReport>(API.staticSnapshot);
  if (!isReport(report)) throw new Error("Static snapshot is malformed.");
  return { report, mode: "static" };
}

export const fetchHistory = () => requestJson<SnapshotSummary[]>(API.history);
export const fetchSnapshot = (id: string) => requestJson<MarketReport>(API.snapshot(id));
export const fetchBotStatus = () => requestJson<BotStatusResponse>(API.status);
export const fetchBotLlm = () => requestJson<BotLlmInfo>(API.botLlm);
export const askBotAnalyst = (question: string) =>
  requestJson<BotAskResponse>(API.botAsk, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question }),
  });
export const triggerRefresh = (tier: RefreshTier = "full") =>
  requestJson<MarketReport>(API.refresh(tier), { method: "POST" });
export const updateSchedule = (payload: ScheduleUpdateRequest) =>
  requestJson<ScheduleConfig>(API.schedule, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
export const updateXRadarConfig = (payload: XRadarConfigUpdate) =>
  requestJson<XRadarConfig>(API.xConfig, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
export const triggerXRadarScan = () => requestJson<VerifiedXSignal[]>(API.xScan, { method: "POST" });
export const verifyXPost = (payload: VerifyPostRequest) =>
  requestJson<VerifiedXSignal>(API.xVerifyPost, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });

/** Downloads a server export, surfacing API errors instead of navigating to a JSON error page. */
export async function downloadExport(url: string, fallbackName: string): Promise<void> {
  const res = await fetch(url);
  if (!res.ok) throw new ApiError(`Export failed (HTTP ${res.status})`, res.status);
  const disposition = res.headers.get("content-disposition") ?? "";
  const match = /filename="?([^";]+)"?/i.exec(disposition);
  const blob = await res.blob();
  saveBlob(blob, match?.[1] ?? fallbackName);
}

export function saveBlob(blob: Blob, filename: string): void {
  const href = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = href;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(href), 1000);
}
