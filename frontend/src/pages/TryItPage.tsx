import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router";
import { ApiError } from "../api/client";
import {
  DEFAULT_ENGINE,
  engine,
  engineBase,
  enginePost,
  setEngineBase,
  type LiveMutation,
  type LiveRun,
  type LiveSite,
} from "../api/engine";
import { SHOWCASE } from "../api/client";
import { Button, SendIcon } from "../components/ui/Button";
import { SectionHeader } from "../components/ui/Cards";
import { Spinner } from "../components/ui/Feedback";
import { SegmentedTabs } from "../components/ui/Navigation";
import { useTitle } from "../lib/useTitle";

const MUTATIONS: { id: LiveMutation; title: string; text: string; expect: string }[] = [
  {
    id: "rename",
    title: "Rename the button",
    text: "The button keeps its look, but its internal ID and classes change.",
    expect: "Expected: without HealWright the test fails; with HealWright it heals and passes.",
  },
  {
    id: "distractor",
    title: "Introduce a look-alike",
    text: "An identical-looking fake takes the button's place; the real one is renamed and moved.",
    expect: "Expected: HealWright rejects the fake and uses the real button, or stays red.",
  },
  {
    id: "regression",
    title: "Remove the button",
    text: "The button is gone: a genuine problem that must not be hidden.",
    expect: "Expected: the test fails with and without HealWright; nothing is faked.",
  },
  {
    id: "all",
    title: "All three, in a row",
    text: "Rename, look-alike and removal, one after another, with a combined report.",
    expect: "About 4 to 8 minutes, depending on the pace.",
  },
];

type EngineState = "checking" | "starting" | "online" | "offline" | "disabled";

const LAUNCH_URL = "healwright://start";
const LAUNCH_WAIT_MS = 90_000;

function EngineBar({
  state,
  onRetry,
  onLaunch,
}: {
  state: EngineState;
  onRetry: () => void;
  onLaunch: () => void;
}) {
  const [url, setUrl] = useState(engineBase() || DEFAULT_ENGINE);
  if (state === "online") {
    return (
      <p className="flex items-center gap-2 text-sm text-muted" role="status">
        <span aria-hidden="true" className="h-2 w-2 rounded-full bg-emerald-500" />
        Engine connected{SHOWCASE ? ` at ${engineBase()}` : " (this machine)"}. Runs happen on that machine; this page shows
        what it reports.
      </p>
    );
  }
  if (state === "checking") {
    return (
      <p className="flex items-center gap-2 text-sm text-muted" role="status">
        <Spinner size={14} label="Checking" /> Looking for the HealWright engine...
      </p>
    );
  }
  if (state === "starting") {
    return (
      <div role="status" className="flex flex-wrap items-center gap-3 rounded-2xl border border-line bg-surface px-4 py-3 text-sm">
        <Spinner size={16} label="Starting" />
        <span>
          <strong>Starting the engine on this laptop...</strong> A minimised &quot;HealWright engine&quot; window opens; this
          page connects as soon as it answers (usually 5 to 15 seconds). If Chrome asks to open the HealWright engine,
          choose Open (tick &quot;Always allow&quot;).
        </span>
      </div>
    );
  }
  if (state === "disabled") {
    return (
      <div role="alert" className="rounded-2xl border border-line-strong bg-chip px-4 py-3 text-sm">
        This engine runs in public mode, where live heals are switched off. Run the engine on your own machine to use Try it.
      </div>
    );
  }
  return (
    <div role="alert" className="space-y-3 rounded-2xl border border-amber-500/40 bg-amber-500/10 px-4 py-3 text-sm">
      <p>
        <strong>The HealWright engine is not reachable.</strong> Live heals run on your own machine. Start it in the project
        folder, then retry:
      </p>
      <pre className="overflow-x-auto rounded-lg bg-ink px-3 py-2 font-mono text-xs text-bg">uv run healwright serve</pre>
      {SHOWCASE ? (
        <div className="flex flex-wrap items-center gap-3">
          <Button onClick={onLaunch}>Start the engine on this laptop</Button>
          <span className="text-xs text-muted">
            Needs the one-time link setup on the laptop:{" "}
            <code className="font-mono">uv run python scripts/install_launcher.py</code>
          </span>
        </div>
      ) : null}
      {SHOWCASE ? (
        <div className="flex flex-wrap items-center gap-2">
          <label htmlFor="engine-url" className="text-muted">
            Engine address
          </label>
          <input
            id="engine-url"
            value={url}
            onChange={(e) => {
              setUrl(e.target.value);
            }}
            className="w-64 rounded-lg border border-line-strong bg-surface px-2 py-1 font-mono text-xs"
          />
          <Button
            variant="secondary"
            onClick={() => {
              setEngineBase(url);
              onRetry();
            }}
          >
            Connect
          </Button>
          <span className="text-xs text-muted">Chrome may ask to allow access to devices on your local network: allow it.</span>
        </div>
      ) : (
        <Button variant="secondary" onClick={onRetry}>
          Retry
        </Button>
      )}
    </div>
  );
}

const EXAMPLES = [
  { label: "Login page", url: "https://www.saucedemo.com/" },
  { label: "Product list", url: "https://www.saucedemo.com/inventory.html" },
  { label: "A product (Bike Light)", url: "https://www.saucedemo.com/inventory-item.html?id=0" },
  { label: "Cart", url: "https://www.saucedemo.com/cart.html" },
];

interface PagePlan {
  url: string;
  page: string;
  label: string;
  target: string;
  note: string;
}

export function TryItPage() {
  useTitle("Try it", "Break a real practice website and watch HealWright heal a real Playwright test, live.");
  const navigate = useNavigate();
  const [state, setState] = useState<EngineState>("checking");
  const [sites, setSites] = useState<LiveSite[]>([]);
  const [mutation, setMutation] = useState<LiveMutation>("distractor");
  const [pace, setPace] = useState<"slow" | "normal" | "fast">("normal");
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const [current, setCurrent] = useState<LiveRun | null>(null);
  const [url, setUrl] = useState("https://www.saucedemo.com/inventory.html");
  const [plan, setPlan] = useState<PagePlan | null>(null);
  const [planError, setPlanError] = useState<string | null>(null);

  const applySites = useCallback((r: { items: LiveSite[]; enabled: boolean }) => {
    setSites(r.items);
    setState(r.enabled ? "online" : "disabled");
    if (r.enabled) {
      engine<{ run: LiveRun | null }>("/live/current")
        .then((c) => {
          setCurrent(c.run);
        })
        .catch(() => undefined);
    }
  }, []);

  /** Open the healwright:// link (the laptop starts its engine), then wait until it answers. */
  const launch = useCallback(() => {
    setState("starting");
    window.location.href = LAUNCH_URL;
    const started = Date.now();
    const tick = () => {
      engine<{ items: LiveSite[]; enabled: boolean }>("/live/sites")
        .then(applySites)
        .catch(() => {
          if (Date.now() - started < LAUNCH_WAIT_MS) window.setTimeout(tick, 1500);
          else setState("offline");
        });
    };
    window.setTimeout(tick, 1500);
  }, [applySites]);

  const connect = useCallback(() => {
    setState("checking");
    engine<{ items: LiveSite[]; enabled: boolean }>("/live/sites")
      .then(applySites)
      .catch(() => {
        // hosted page: start the laptop's engine automatically, once per visit
        let tried = true;
        try {
          tried = sessionStorage.getItem("hw-launched") === "1";
          sessionStorage.setItem("hw-launched", "1");
        } catch {
          tried = false;
        }
        if (SHOWCASE && !tried) launch();
        else setState("offline");
      });
  }, [applySites, launch]);

  useEffect(() => {
    connect();
  }, [connect]);


  // ask the engine which test this address maps to (the engine decides, not this page)
  useEffect(() => {
    if (state !== "online") return undefined;
    setPlan(null);
    setPlanError(null);
    const t = window.setTimeout(() => {
      engine<PagePlan>(`/live/plan?url=${encodeURIComponent(url)}`)
        .then(setPlan)
        .catch((e: unknown) => {
          setPlanError(e instanceof ApiError ? e.message : String(e));
        });
    }, 350);
    return () => {
      window.clearTimeout(t);
    };
  }, [url, state]);

  const run = () => {
    setError(null);
    setStarting(true);
    enginePost<LiveRun>("/live/runs", { url, mutation, pace, watch: true })
      .then((r) => {
        void navigate(`/try/runs/${r.id}`);
      })
      .catch((e: unknown) => {
        setError(e instanceof ApiError ? e : new ApiError(0, "UNKNOWN", String(e), null));
        setStarting(false);
      });
  };

  return (
    <div className="space-y-6">
      <SectionHeader as="h1" eyebrow="Try it" title="Break a real website," italic="watch it heal">
        Enter a Sauce Demo page, choose how to break it and press Run heal. The test opens in its own Chrome window on
        the engine&apos;s laptop and this page follows it live: the engine&apos;s own commentary, progress, and the final
        report, with the same test run first without HealWright and then with it.
      </SectionHeader>

      <EngineBar state={state} onRetry={connect} onLaunch={launch} />

      {current ? (
        <div className="flex flex-wrap items-center gap-3 rounded-2xl border border-line bg-surface px-4 py-3 text-sm">
          <Spinner size={14} label="Running" />A heal is already running on the engine ({current.site.name}: {current.test.label}).
          <Link to={`/try/runs/${current.id}`} className="font-semibold underline">
            Watch it live
          </Link>
        </div>
      ) : null}

      <section aria-labelledby="which" className="rounded-3xl border border-line bg-surface p-5 text-sm">
        <h2 id="which" className="font-semibold">
          Which websites work
        </h2>
        <ul className="mt-2 list-disc space-y-1 pl-5 text-muted">
          <li>
            Only websites built for practising test automation are offered, each with its public demo account. No real
            personal data, payments or orders are ever used.
          </li>
          <li>
            The change happens <strong>only in the engine&apos;s own browser</strong>. The real website is never modified.
          </li>
          <li>
            HealWright suits sites whose buttons do something observable when clicked: the page changes, content appears, or
            a request goes to the server. Steps with no visible effect cannot be confirmed, so the test stays red.
          </li>
          <li>
            Not suitable: sites behind CAPTCHAs, bot protection or one-time login codes, content inside iframes, and anything
            that would place real orders. HealWright repeats earlier steps on a private copy of the page.
          </li>
          <li>The engine runs one heal at a time. A practice site that is slow or down can make a run fail before it starts.</li>
        </ul>
      </section>

      {state === "online" && sites.length > 0 ? (
        <>
          <section aria-labelledby="site" className="rounded-3xl border border-line bg-surface p-5">
            <h2 id="site" className="text-sm font-semibold">
              1. Sauce Demo page
            </h2>
            <p className="mt-1 text-sm text-muted">
              Enter any page of Sauce Demo (saucedemo.com), a demo shop built for practising test automation. The engine
              picks the ready-made test for that page and shows it below before you run.
            </p>
            <div className="mt-3 flex flex-wrap items-center gap-2">
              <label htmlFor="page-url" className="sr-only">
                Sauce Demo page address
              </label>
              <input
                id="page-url"
                value={url}
                onChange={(e) => {
                  setUrl(e.target.value);
                }}
                spellCheck={false}
                className="min-w-[18rem] flex-1 rounded-xl border border-line-strong bg-bg px-3 py-2 font-mono text-sm"
                placeholder="https://www.saucedemo.com/"
              />
            </div>
            <div className="mt-2 flex flex-wrap gap-2 text-xs">
              {EXAMPLES.map((ex) => (
                <button
                  key={ex.url}
                  type="button"
                  onClick={() => {
                    setUrl(ex.url);
                  }}
                  className="rounded-full border border-line px-3 py-1 text-muted hover:border-line-strong hover:text-ink"
                >
                  {ex.label}
                </button>
              ))}
            </div>
            <div className="mt-3 rounded-2xl border border-line bg-bg px-4 py-3 text-sm" aria-live="polite">
              {plan ? (
                <>
                  <p>
                    <span className="text-muted">Test: </span>
                    <strong>{plan.label}</strong>
                    <span className="text-muted"> · breaks {plan.target}</span>
                  </p>
                  <p className="mt-1 text-xs text-muted">{plan.note}</p>
                </>
              ) : planError ? (
                <p className="text-red-600">{planError}</p>
              ) : (
                <p className="text-muted">Checking the address with the engine...</p>
              )}
            </div>
          </section>

          <section aria-labelledby="change" className="rounded-3xl border border-line bg-surface p-5">
            <h2 id="change" className="text-sm font-semibold">
              2. How to break it
            </h2>
            <div className="mt-3 grid gap-3 md:grid-cols-2 xl:grid-cols-4" role="radiogroup" aria-label="Change">
              {MUTATIONS.map((m) => (
                <button
                  key={m.id}
                  type="button"
                  role="radio"
                  aria-checked={mutation === m.id}
                  onClick={() => {
                    setMutation(m.id);
                  }}
                  className={`rounded-2xl border p-4 text-left text-sm transition ${
                    mutation === m.id ? "border-accent bg-accent/10" : "border-line hover:border-line-strong"
                  }`}
                >
                  <span className="block font-semibold">{m.title}</span>
                  <span className="mt-1 block text-muted">{m.text}</span>
                  <span className="mt-2 block text-xs text-muted">{m.expect}</span>
                </button>
              ))}
            </div>
          </section>

          <section className="flex flex-wrap items-center gap-4 rounded-3xl border border-line bg-surface p-5">
            <div className="flex items-center gap-3 text-sm">
              <span className="text-muted">Pace</span>
              <SegmentedTabs
                label="Pace"
                value={pace}
                onChange={setPace}
                options={[
                  { value: "slow", label: "Slow" },
                  { value: "normal", label: "Normal" },
                  { value: "fast", label: "Fast" },
                ]}
              />
            </div>
            <p className="text-sm text-muted">The test opens in its own Chrome window on the engine&apos;s laptop, with HealWright&apos;s panel inside the page.</p>
            <div className="ml-auto flex items-center gap-3">
              {error ? (
                <p role="alert" className="text-sm text-red-600">
                  {error.message}
                </p>
              ) : null}
              <Button onClick={run} disabled={starting || !!current || !plan} icon={starting ? <Spinner size={14} label="Starting" /> : <SendIcon />}>
                {starting ? "Starting..." : "Run heal"}
              </Button>
            </div>
          </section>
        </>
      ) : null}
    </div>
  );
}
