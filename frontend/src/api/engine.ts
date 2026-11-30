import { ApiError, SHOWCASE } from "./client";

/**
 * The HealWright engine that runs live heals ("Try it"). It always runs on the user's own
 * machine (`uv run healwright serve`). The local web app talks to it on the same origin;
 * the hosted site (showcase build) talks to it at http://127.0.0.1:8000 by default
 * (Chrome asks once to allow access to the local network). Nothing on these pages is
 * invented: every value shown comes from the engine's responses.
 */
const KEY = "hw-engine";
export const DEFAULT_ENGINE = "http://127.0.0.1:8000";

export function engineBase(): string {
  if (!SHOWCASE) return "";
  try {
    return localStorage.getItem(KEY) ?? DEFAULT_ENGINE;
  } catch {
    return DEFAULT_ENGINE;
  }
}

export function setEngineBase(url: string): void {
  try {
    localStorage.setItem(KEY, url.replace(/\/+$/, ""));
  } catch {
    /* private mode: the default stays in use */
  }
}

/** Where the engine's own pages live (heal events, runs): the local app itself, or the engine. */
export function engineAppUrl(path: string): string {
  return SHOWCASE ? `${engineBase()}${path}` : path;
}

export async function engine<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    const headers = new Headers(init?.headers);
    headers.set("Accept", "application/json");
    res = await fetch(`${engineBase()}/api/v1${path}`, { ...init, headers });
  } catch {
    throw new ApiError(0, "ENGINE_OFFLINE", "The HealWright engine is not reachable.", null);
  }
  const body: unknown = await res.json().catch(() => null);
  if (!res.ok) {
    const err = (body as { error?: { code: string; message: string; request_id: string | null } } | null)?.error;
    if (err) throw new ApiError(res.status, err.code, err.message, err.request_id);
    throw new ApiError(res.status, "HTTP_ERROR", `HTTP ${res.status}`, null);
  }
  return body as T;
}

export function enginePost<T>(path: string, data: unknown): Promise<T> {
  return engine<T>(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) });
}

/** The latest frame of the test's browser (Chrome screencast), as an object URL. */
export async function engineFrame(runId: string): Promise<string | null> {
  try {
    const res = await fetch(`${engineBase()}/api/v1/live/runs/${runId}/frame`, { cache: "no-store" });
    if (!res.ok) return null;
    return URL.createObjectURL(await res.blob());
  } catch {
    return null;
  }
}

export interface LiveTest {
  id: string;
  label: string;
  target: string;
}

export interface LiveSite {
  id: string;
  name: string;
  url: string;
  about: string;
  tests: LiveTest[];
}

export type LiveMutation = "rename" | "distractor" | "regression" | "all";

/** A director event: a stage headline or an engine event, exactly as the engine wrote it. */
export interface LiveEvent {
  phase: string; // "without" | "with"
  scenario: string;
  step?: string;
  stage?: string;
  caption?: string;
  event?: string;
  tech?: string | null;
  t?: string;
}

export interface LiveSummary {
  mutation: string;
  test_passed: boolean;
  wall_s: number;
  expectation_met: boolean;
  why: string;
  report: { badge: string; headline: string; color: string; rows: [string, string][] };
  without_healwright: { passed: boolean; error: string };
  events: { id: string; run_id: string; diff: string | null; decision: { status: string; tier: number | null; reason: string; locator: string | null } ; timings_ms: Record<string, number> }[];
}

export interface LiveRun {
  id: string;
  site: Omit<LiveSite, "tests">;
  test: LiveTest & { flow?: string };
  mutation: LiveMutation;
  watch: boolean;
  pace: string;
  stage: "queued" | "running" | "done" | "error";
  running: boolean;
  phase: string; // "Queued" | "normal" | "without" | "with" | "complete"
  scenario: string;
  started_at: number;
  elapsed_s: number;
  lines_total: number;
  lines: string[];
  events_total: number;
  events: LiveEvent[];
  has_frame: boolean;
  flow_code: string;
  summaries: LiveSummary[];
  exit_code: number | null;
  error: string | null;
}
