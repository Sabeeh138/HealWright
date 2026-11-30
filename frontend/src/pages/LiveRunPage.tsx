import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useParams } from "react-router";
import { ApiError } from "../api/client";
import { engine, engineAppUrl, engineFrame, type LiveEvent, type LiveRun, type LiveSummary } from "../api/engine";
import { Spinner } from "../components/ui/Feedback";
import { TerminalCard } from "../components/ui/Cards";
import { useTitle } from "../lib/useTitle";

/* Everything on this page is the engine's own data: frames from Chrome's screencast of
   the test browser, the director's events (the same lines the panel inside the tested
   page shows), the runner's output and its summaries. Nothing is generated here. */

type Mood = "neutral" | "analysing" | "alert" | "confirmed" | "failed";
const MOOD_COLOR: Record<Mood, string> = {
  neutral: "#64748b",
  analysing: "#2563eb",
  alert: "#d97706",
  confirmed: "#16a34a",
  failed: "#dc2626",
};
const EYES: Record<Mood, string> = {
  neutral: "M17 22h4M27 22h4",
  analysing: "M19 22h4M29 22h4",
  alert: "M19 20v4M29 20v4",
  confirmed: "M17 23l2-2 2 2M27 23l2-2 2 2",
  failed: "M17 21l4 2M31 21l-4 2",
};

function moodOf(stage: string | undefined, phase: string, summary?: LiveSummary): Mood {
  if (!stage) return "neutral";
  if (stage === "The change") return "alert";
  if (["The search", "Second opinion", "The check"].includes(stage)) return "analysing";
  if (stage === "The result") {
    if (phase === "without") return "failed";
    return summary ? (summary.expectation_met ? "confirmed" : "failed") : "confirmed";
  }
  if (stage === "The look-alike" || stage === "The decision") return "confirmed";
  return "neutral";
}

function Robot({ mood }: { mood: Mood }) {
  const reduce = useReducedMotion();
  const c = MOOD_COLOR[mood];
  return (
    <motion.svg
      viewBox="0 0 48 48"
      className="h-11 w-11 shrink-0"
      aria-hidden="true"
      animate={reduce ? undefined : { y: [0, -3, 0] }}
      transition={{ duration: 5, repeat: Infinity, ease: "easeInOut" }}
    >
      <line x1="24" y1="5" x2="24" y2="11" stroke="currentColor" strokeOpacity=".55" strokeWidth="1.6" strokeLinecap="round" />
      <motion.circle
        cx="24"
        cy="4.5"
        r="2.6"
        fill={c}
        animate={reduce || mood !== "analysing" ? { opacity: 1 } : { opacity: [1, 0.25, 1] }}
        transition={{ duration: 1.2, repeat: mood === "analysing" ? Infinity : 0 }}
      />
      <rect x="8" y="11" width="32" height="25" rx="8" fill="#0f172a" />
      <rect x="11.5" y="14.5" width="25" height="15" rx="4.5" fill="#111827" stroke={c} strokeWidth="1.2" style={{ transition: "stroke .5s" }} />
      <path d={EYES[mood]} stroke={c} strokeWidth="2" strokeLinecap="round" fill="none" style={{ transition: "stroke .5s" }} />
      <rect x="18" y="36" width="12" height="4" rx="2" fill="#334155" />
      <rect x="13" y="40" width="22" height="4" rx="2" fill="#cbd5e1" />
    </motion.svg>
  );
}

const PHASES = [
  { id: "normal", label: "Normal run", detail: "records how the site works" },
  { id: "without", label: "Without HealWright", detail: "the changed page, plain Playwright" },
  { id: "with", label: "With HealWright", detail: "the changed page, healing" },
  { id: "complete", label: "Report", detail: "results of both runs" },
];

function PhaseBar({ run }: { run: LiveRun }) {
  const at = PHASES.findIndex((p) => p.id === run.phase);
  return (
    <ol className="grid grid-cols-2 gap-2 md:grid-cols-4" aria-label="Progress">
      {PHASES.map((p, i) => {
        const done = run.stage === "done" || i < at;
        const current = i === at && run.running;
        return (
          <li
            key={p.id}
            className={`rounded-2xl border px-3 py-2 text-xs transition-colors ${
              current ? "border-accent bg-accent/10" : done ? "border-line bg-chip" : "border-line opacity-60"
            }`}
          >
            <span className="flex items-center gap-2 font-semibold text-ink">
              {current ? <Spinner size={12} label="In progress" /> : <span aria-hidden="true">{done ? "✓" : `${i + 1}`}</span>}
              {p.label}
            </span>
            <span className="mt-0.5 block text-muted">{p.detail}</span>
          </li>
        );
      })}
    </ol>
  );
}

function LiveView({ run }: { run: LiveRun }) {
  const [src, setSrc] = useState<string | null>(null);
  const running = run.running;
  useEffect(() => {
    const flag = { stop: false };
    const stopped = () => flag.stop; // read after each await (the effect may have ended)
    let last: string | null = null;
    const tick = async () => {
      while (!stopped()) {
        const url = await engineFrame(run.id);
        if (stopped()) {
          if (url) URL.revokeObjectURL(url);
          break;
        }
        if (url) {
          setSrc(url);
          if (last) URL.revokeObjectURL(last);
          last = url;
        }
        if (!running) break;
        await new Promise((r) => setTimeout(r, 220));
      }
    };
    void tick();
    return () => {
      flag.stop = true;
    };
  }, [run.id, running]);
  return (
    <figure className="self-start overflow-hidden rounded-3xl border border-line bg-black">
      <div className="flex items-center justify-between gap-3 border-b border-white/10 px-4 py-2 text-xs text-zinc-300">
        <span className="flex items-center gap-2">
          {running ? (
            <>
              <span className="h-2 w-2 animate-pulse rounded-full bg-red-500" aria-hidden="true" /> LIVE
            </>
          ) : (
            "Last frame"
          )}
          <span className="text-zinc-500">· the test&apos;s own browser, streamed by Chrome</span>
        </span>
        <span className="font-mono text-zinc-500">{run.site.url}</span>
      </div>
      {src ? (
        <img src={src} alt="The test browser, live" className="block w-full" />
      ) : (
        <div className="flex aspect-[16/10] items-center justify-center gap-2 text-sm text-zinc-400">
          <Spinner size={16} label="Waiting" /> Waiting for the browser to start...
        </div>
      )}
    </figure>
  );
}

function groupTitle(e: LiveEvent): string {
  const side = e.phase === "without" ? "Without HealWright" : e.phase === "with" ? "With HealWright" : e.phase;
  return e.scenario ? `${e.scenario.replace(/^Scenario /, "Scenario ")} · ${side}` : side;
}

function Commentary({ run }: { run: LiveRun }) {
  const reduce = useReducedMotion();
  const feed = useRef<HTMLDivElement | null>(null);
  const latestHeadline = [...run.events].reverse().find((e) => e.caption);
  const summary = run.summaries[run.summaries.length - 1];
  const mood = moodOf(latestHeadline?.stage, latestHeadline?.phase ?? "", run.running ? undefined : summary);
  useEffect(() => {
    feed.current?.scrollTo({ top: feed.current.scrollHeight, behavior: reduce ? "auto" : "smooth" });
  }, [run.events.length, reduce]);
  return (
    <aside
      aria-label="Live commentary"
      className="flex max-h-[78vh] flex-col overflow-hidden rounded-3xl border border-line bg-surface"
      style={{ ["--mood" as string]: MOOD_COLOR[mood] }}
    >
      <header className="flex items-center gap-3 border-b border-line px-5 py-4">
        <span style={{ color: "var(--color-ink, #0f172a)" }}>
          <Robot mood={mood} />
        </span>
        <div className="min-w-0">
          <p className="font-semibold">HealWright</p>
          <p className="flex items-center gap-1.5 text-xs text-muted">
            <span className="h-1.5 w-1.5 rounded-full" style={{ background: MOOD_COLOR[mood] }} aria-hidden="true" />
            Live commentary from the engine
          </p>
        </div>
        {latestHeadline?.step ? (
          <span className="ml-auto rounded-full bg-chip px-3 py-1 text-xs font-semibold text-muted">{latestHeadline.step}</span>
        ) : null}
      </header>
      <div className="border-b border-line px-5 py-4" aria-live="polite">
        <AnimatePresence mode="wait">
          {latestHeadline ? (
            <motion.div
              key={`${latestHeadline.phase}-${latestHeadline.scenario}-${latestHeadline.step}-${latestHeadline.caption}`}
              initial={reduce ? false : { opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              exit={reduce ? undefined : { opacity: 0, y: -4 }}
              transition={{ duration: 0.25 }}
              className="rounded-2xl border border-line bg-bg px-4 py-3"
              style={{ borderLeft: `4px solid ${MOOD_COLOR[mood]}` }}
            >
              <p className="text-[11px] font-bold tracking-[0.12em] uppercase" style={{ color: MOOD_COLOR[mood] }}>
                {latestHeadline.phase === "without" ? "Without HealWright" : "With HealWright"} · {latestHeadline.stage}
              </p>
              <p className="mt-1 text-[17px] leading-snug font-medium">{latestHeadline.caption}</p>
            </motion.div>
          ) : (
            <p className="text-sm text-muted">
              {run.phase === "normal" || run.phase === "Queued"
                ? "The normal run is recording how the site behaves. Commentary starts when the site is changed."
                : "Waiting for the engine..."}
            </p>
          )}
        </AnimatePresence>
      </div>
      <div className="flex items-center justify-between px-5 pt-3 text-[11px] font-bold tracking-[0.12em] text-muted uppercase">
        <span>Engine activity, live</span>
        <span>{run.events.length} events</span>
      </div>
      <div ref={feed} className="min-h-0 flex-1 space-y-1.5 overflow-y-auto px-5 pt-2 pb-5">
        {run.events.map((e, i) => {
          const prev = run.events[i - 1];
          const newGroup = !prev || prev.phase !== e.phase || prev.scenario !== e.scenario;
          return (
            <div key={i}>
              {newGroup ? (
                <p className="mt-3 mb-1 border-t border-line pt-3 text-xs font-semibold text-ink first:mt-0 first:border-0 first:pt-0">
                  {groupTitle(e)}
                </p>
              ) : null}
              <motion.div
                initial={reduce ? false : { opacity: 0, y: 4 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.25 }}
                className={e.caption ? "rounded-lg bg-chip px-2 py-1.5 text-[13px] font-medium" : "grid grid-cols-[3.6rem_1fr] gap-x-2 text-[12.5px] leading-snug"}
              >
                {e.caption ? (
                  <>
                    <span className="text-muted">{e.stage}: </span>
                    {e.caption}
                  </>
                ) : (
                  <>
                    <span className="text-right font-mono text-[11px] text-muted tabular-nums">{e.t?.trim()}</span>
                    <span className="text-ink">{e.event}</span>
                    {e.tech ? (
                      <span className="col-start-2 font-mono text-[11px] break-all whitespace-pre-wrap text-muted">{e.tech}</span>
                    ) : null}
                  </>
                )}
              </motion.div>
            </div>
          );
        })}
      </div>
    </aside>
  );
}

function Badge({ text, color }: { text: string; color: string }) {
  return (
    <span className="rounded-md px-2 py-0.5 text-xs font-bold tracking-wider text-white" style={{ background: color }}>
      {text}
    </span>
  );
}

function Reports({ run }: { run: LiveRun }) {
  if (run.summaries.length === 0) return null;
  return (
    <section aria-labelledby="reports" className="space-y-4">
      <h2 id="reports" className="text-xl font-medium tracking-tight">
        Report
      </h2>
      <div className="grid gap-4 lg:grid-cols-3">
        {run.summaries.map((s) => {
          const rows = Object.fromEntries(s.report.rows);
          const heal = s.events.find((e) => e.decision.status === "healed") ?? s.events[0];
          return (
            <motion.article
              key={s.mutation}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              className="space-y-3 rounded-3xl border border-line bg-surface p-5 text-sm"
            >
              <h3 className="font-semibold">{rows.Scenario ?? s.mutation}</h3>
              <div className="flex items-center justify-between gap-2 rounded-xl bg-chip px-3 py-2">
                <span className="text-muted">Without HealWright</span>
                <Badge text={s.without_healwright.passed ? "PASSED" : "FAILED"} color={s.without_healwright.passed ? "#16a34a" : "#dc2626"} />
              </div>
              {s.without_healwright.error ? (
                <p className="font-mono text-[11px] break-all text-muted">{s.without_healwright.error}</p>
              ) : null}
              <div className="flex items-center justify-between gap-2 rounded-xl bg-chip px-3 py-2">
                <span className="text-muted">With HealWright</span>
                <span className="flex items-center gap-2">
                  <span className="text-xs text-muted">{s.report.headline}</span>
                  <Badge text={s.report.badge} color={s.report.color} />
                </span>
              </div>
              <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1">
                {s.report.rows
                  .filter(([k]) => k !== "Scenario")
                  .map(([k, v]) => (
                    <div key={k} className="contents">
                      <dt className="text-muted">{k}</dt>
                      <dd className="font-medium">{v}</dd>
                    </div>
                  ))}
              </dl>
              {heal?.diff ? (
                <pre className="overflow-x-auto rounded-xl bg-black p-3 font-mono text-[11px] leading-relaxed text-zinc-200">
                  {heal.diff
                    .split("\n")
                    .filter((l) => (l.startsWith("+") || l.startsWith("-")) && !l.startsWith("+++") && !l.startsWith("---"))
                    .join("\n")}
                </pre>
              ) : null}
              {heal ? (
                <a href={engineAppUrl(`/events/${heal.id}`)} className="inline-block text-xs font-semibold underline">
                  Open heal event {heal.id.slice(-8)}
                </a>
              ) : null}
            </motion.article>
          );
        })}
      </div>
    </section>
  );
}

export function LiveRunPage() {
  const { runId = "" } = useParams();
  const [run, setRun] = useState<LiveRun | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [showLog, setShowLog] = useState(false);
  const [showCode, setShowCode] = useState(false);
  const runRef = useRef<LiveRun | null>(null);
  useTitle("Live heal", "A live heal on a real practice website, streamed from the HealWright engine.");

  useEffect(() => {
    let stop = false;
    let timer = 0;
    const poll = () => {
      const prev = runRef.current;
      const since = prev ? prev.lines.length : 0;
      const eventsSince = prev ? prev.events.length : 0;
      engine<LiveRun>(`/live/runs/${runId}?since=${since}&events_since=${eventsSince}`)
        .then((r) => {
          if (stop) return;
          const merged: LiveRun = prev
            ? { ...r, lines: [...prev.lines, ...r.lines], events: [...prev.events, ...r.events] }
            : r;
          runRef.current = merged;
          setRun(merged);
          setError(null);
          if (merged.running) timer = window.setTimeout(poll, 700);
        })
        .catch((e: unknown) => {
          if (stop) return;
          setError(e instanceof ApiError ? e : new ApiError(0, "UNKNOWN", String(e), null));
          timer = window.setTimeout(poll, 2000);
        });
    };
    poll();
    return () => {
      stop = true;
      window.clearTimeout(timer);
    };
  }, [runId]);

  const status = useMemo(() => {
    if (!run) return null;
    if (run.stage === "error") return { text: "Stopped", cls: "bg-red-600" };
    if (run.stage === "done") return { text: "Complete", cls: "bg-emerald-600" };
    return { text: "Running", cls: "bg-accent" };
  }, [run]);

  if (!run) {
    return (
      <div className="space-y-4">
        <Link to="/try" className="text-sm text-muted hover:text-ink">
          ← Try it
        </Link>
        {error ? (
          <div role="alert" className="rounded-2xl border border-amber-500/40 bg-amber-500/10 px-4 py-3 text-sm">
            {error.code === "NOT_FOUND"
              ? "This run is not known to the engine (the engine may have been restarted)."
              : "The HealWright engine is not reachable. Start it with: uv run healwright serve"}
          </div>
        ) : (
          <p className="flex items-center gap-2 text-sm text-muted">
            <Spinner size={14} label="Loading" /> Connecting to the engine...
          </p>
        )}
      </div>
    );
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <Link to="/try" className="text-sm text-muted hover:text-ink">
            ← Try it
          </Link>
          <h1 className="mt-1 text-2xl font-medium tracking-tight md:text-3xl">
            {run.test.label} <span className="font-serif font-normal italic">on {run.site.name}</span>
          </h1>
          <p className="mt-1 text-sm text-muted">
            Change: {run.mutation === "all" ? "rename, look-alike and removal, in a row" : run.mutation === "distractor" ? "look-alike button" : run.mutation === "regression" ? "button removed" : "button renamed"}
            {run.scenario ? ` · ${run.scenario}` : ""} · breaks {run.test.target} · pace {run.pace}
          </p>
        </div>
        <div className="flex items-center gap-3 text-sm">
          <span className="font-mono text-muted tabular-nums">{run.elapsed_s.toFixed(0)} s</span>
          {status ? <span className={`rounded-full px-3 py-1 text-xs font-semibold text-white ${status.cls}`}>{status.text}</span> : null}
        </div>
      </div>

      <PhaseBar run={run} />

      {run.error ? (
        <div role="alert" className="rounded-2xl border border-red-500/40 bg-red-500/10 px-4 py-3 text-sm">
          {run.error}
        </div>
      ) : null}
      {error ? (
        <p role="status" className="text-sm text-amber-600">
          Lost contact with the engine; retrying...
        </p>
      ) : null}

      {run.watch && run.running ? (
        <div role="status" className="flex items-center gap-3 rounded-2xl border border-line bg-surface px-4 py-3 text-sm">
          <span className="h-2 w-2 animate-pulse rounded-full bg-red-500" aria-hidden="true" />
          The test is running live in its own Chrome window on the engine&apos;s laptop. This page follows the engine step by
          step.
        </div>
      ) : null}
      {run.watch ? <Commentary run={run} /> : (
        <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_420px]">
          <LiveView run={run} />
          <Commentary run={run} />
        </div>
      )}

      <Reports run={run} />

      <div className="flex flex-wrap gap-3 text-sm">
        <button type="button" className="underline" onClick={() => {
            setShowCode((v) => !v);
          }} aria-expanded={showCode}>
          {showCode ? "Hide" : "Show"} the Playwright test being run
        </button>
        <button type="button" className="underline" onClick={() => {
            setShowLog((v) => !v);
          }} aria-expanded={showLog}>
          {showLog ? "Hide" : "Show"} the engine&apos;s exact output ({run.lines.length} lines)
        </button>
      </div>
      {showCode ? (
        <TerminalCard title={run.test.flow ?? "test"}>
          <pre className="overflow-x-auto text-xs leading-relaxed whitespace-pre">{run.flow_code}</pre>
        </TerminalCard>
      ) : null}
      {showLog ? (
        <TerminalCard title="healwright live (engine output)">
          <pre className="max-h-[60vh] overflow-auto text-xs leading-relaxed whitespace-pre">{run.lines.join("\n")}</pre>
        </TerminalCard>
      ) : null}
    </div>
  );
}
