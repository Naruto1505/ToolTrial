import { useState, useEffect } from "react";
import {
  LayoutDashboard,
  SquareTerminal,
  ClipboardCheck,
  GitCompareArrows,
  Database,
  BookOpen,
  PanelLeft,
  ChevronRight,
  Download,
  Sun,
  Moon,
  Play,
  RotateCcw,
  ListFilter,
} from "lucide-react";
import {
  methods,
  initial,
  compare,
  title,
  training,
  datasets,
  catalog,
  choose,
  rank,
  type Saved,
  type Config,
  type Decision,
  type Filter,
} from "./engine";
import {
  Pair,
  SuiteMenu,
  Overview,
  Table,
  Dialog,
  Badge,
  Range,
} from "./components";
import {
  Playground,
  Evaluations,
  Summary,
  Recent,
  Datasets,
  examples,
  type Kind,
} from "./views";
const tabs = [
  "Overview",
  "Playground",
  "Evaluations",
  "Experiments",
  "Datasets",
] as const;
type Tab = (typeof tabs)[number];
const icons = [
  LayoutDashboard,
  SquareTerminal,
  ClipboardCheck,
  GitCompareArrows,
  Database,
];
const descriptions = [
  "",
  "Test a request with the local classifier. No actions are executed.",
  "Inspect individual decisions and review changes against a baseline.",
  "Compare two configurations and revisit saved results.",
  "Explore the synthetic prompts, labels and available tools.",
];
function loadHistory(): Saved[] {
  try {
    return JSON.parse(localStorage.getItem("tooltrial.b.history") || "[]")
      .filter(
        (s: Saved) =>
          methods.includes(s.before) &&
          methods.includes(s.after) &&
          s.before !== s.after &&
          Number.isInteger(s.threshold) &&
          s.threshold >= 22 &&
          s.threshold <= 100 &&
          Number.isFinite(s.at) &&
          ["standard", "challenge"].includes(s.suite) &&
          s.digest === datasets[s.suite].digest,
      )
      .slice(0, 30);
  } catch {
    return [];
  }
}
const logo = (
  <div className="brand">
    <svg viewBox="0 0 34 34" width="32" height="32" aria-hidden="true">
      <rect x="1" y="1" width="32" height="32" rx="9" fill="#7966f6" />
      <path
        d="M7 10H27M12 10V24M22 10V17L17 22"
        fill="none"
        stroke="white"
        strokeWidth="3.1"
        strokeLinecap="round"
      />
      <circle cx="23.6" cy="23.5" r="2.4" fill="#b4f4df" />
    </svg>
    <span className="hide">ToolTrial</span>
  </div>
);
export default function App() {
  const [page, setPage] = useState<Tab>("Overview"),
    [config, setConfig] = useState<Config>(initial),
    [filter, setFilter] = useState<Filter>("all"),
    [request, setRequest] = useState(examples[0]),
    [kind, setKind] = useState<Kind>("cases");
  const [mini, setMini] = useState(false),
    [open, setOpen] = useState(false),
    [light, setLight] = useState(() => {
      try {
        return localStorage.getItem("tooltrial.b.light") === "1";
      } catch {
        return false;
      }
    });
  const [saved, setSaved] = useState(loadHistory),
    [message, say] = useState(""),
    [dialog, show] = useState<"guide" | "run" | Decision | null>(null),
    [draft, setDraft] = useState(initial);
  const d = compare(config);
  useEffect(() => {
    document.documentElement.classList.toggle("light", light);
    try {
      localStorage.setItem("tooltrial.b.light", light ? "1" : "0");
    } catch {
      /* Private session */
    }
  }, [light]);
  useEffect(() => {
    const close = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpen(false);
    };
    window.addEventListener("keydown", close);
    return () => window.removeEventListener("keydown", close);
  }, []);
  useEffect(() => {
    if (message) {
      const t = setTimeout(() => say(""), 3200);
      return () => clearTimeout(t);
    }
  }, [message]);
  function go(next: Tab, mode: Filter = "all") {
    setPage(next);
    setFilter(mode);
    setOpen(false);
    show(null);
    window.scrollTo(0, 0);
  }
  function update(c: Config) {
    setConfig(c);
    setFilter("all");
  }
  function remember(list: Saved[], text: string) {
    setSaved(list);
    try {
      localStorage.setItem("tooltrial.b.history", JSON.stringify(list));
      say(text);
    } catch {
      say("Storage unavailable. Changes apply to this session only.");
    }
  }
  function save(c: Config) {
    update(c);
    go("Experiments");
    remember(
      [
        { ...c, digest: datasets[c.suite].digest, at: Date.now() },
        ...saved,
      ].slice(0, 30),
      "Comparison saved in Experiments",
    );
  }
  function download() {
    const payload =
      page === "Datasets"
        ? kind === "training"
          ? training
          : kind === "tools"
            ? catalog
            : datasets[config.suite].cases
        : page === "Playground"
          ? {
              request,
              threshold: config.threshold / 100,
              proposal: request.trim()
                ? choose(rank(request), config.threshold)
                : null,
            }
          : {
              suite: config.suite,
              digest: datasets[config.suite].digest,
              synthetic: true,
              baseline: title(config.before, config.threshold),
              candidate: title(config.after, config.threshold),
              comparison: d,
            };
    const a = document.createElement("a");
    a.href = URL.createObjectURL(
      new Blob([JSON.stringify(payload, null, 2)], {
        type: "application/json",
      }),
    );
    a.download =
      "tooltrial-" + page.toLowerCase() + "-" + config.suite + ".json";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 2000);
  }
  return (
    <div className={(mini ? "mini " : "") + (open ? "open" : "")}>
      <button
        className="navShade"
        aria-label="Close menu"
        onClick={() => setOpen(false)}
      />
      <aside>
        {logo}
        <div className="eyebrow">Workspace</div>
        <nav>
          {tabs.map((t, i) => {
            const Icon = icons[i];
            return (
              <button
                key={t}
                title={t}
                aria-label={t}
                aria-current={t === page ? "page" : undefined}
                className={"nav " + (t === page ? "active" : "")}
                onClick={() => go(t)}
              >
                <Icon size={17} />
                <span className="hide">{t}</span>
              </button>
            );
          })}
        </nav>
        <div className="foot">
          <button
            className="nav"
            aria-label="Quick guide"
            onClick={() => {
              setOpen(false);
              show("guide");
            }}
          >
            <BookOpen size={17} />
            <span className="hide">Quick guide</span>
          </button>
          <div className="footinfo">
            <span className="dot" />
            <div className="hide">
              Local session<small>Browser only</small>
            </div>
          </div>
        </div>
      </aside>
      <div className="app">
        <header className="top">
          <div className="flex">
            <button
              className="ic"
              aria-label="Toggle sidebar"
              onClick={() =>
                window.matchMedia("(max-width:900px)").matches
                  ? setOpen(!open)
                  : setMini(!mini)
              }
            >
              <PanelLeft size={17} />
            </button>
            <div className="divider desktop" />
            <span className="desktop">Workspace</span>
            <div className="mobile">{logo}</div>
            <ChevronRight size={15} />
            <strong>{page}</strong>
          </div>
          <div className="flex">
            <button aria-label="Export JSON" onClick={download}>
              <Download size={17} />
              <span className="desktopText">Export JSON</span>
            </button>
            <i className="divider" />
            <button
              className="ic"
              aria-label="Switch theme"
              onClick={() => setLight(!light)}
            >
              {light ? <Moon size={17} /> : <Sun size={17} />}
            </button>
          </div>
        </header>
        <main>
          <div className="row heading">
            <div>
              <h1>{page}</h1>
              <p className="subtitle">
                {descriptions[tabs.indexOf(page)] ||
                  "Compare tool selection across " +
                    d.b.total +
                    " synthetic support requests."}
              </p>
            </div>
            <div className="flex main-actions">
              {page === "Playground" ? (
                <button
                  className="btn"
                  onClick={() => {
                    setRequest(examples[0]);
                    update({ ...config, threshold: 45 });
                  }}
                >
                  <RotateCcw size={16} />
                  Reset request
                </button>
              ) : (
                <>
                  {(page !== "Datasets" || kind === "cases") && (
                    <SuiteMenu config={config} update={update} />
                  )}
                  {page !== "Datasets" && (
                    <button
                      className="btn primary"
                      onClick={() => {
                        setDraft(config);
                        show("run");
                      }}
                    >
                      <Play size={16} />
                      Run evaluation
                    </button>
                  )}
                </>
              )}
            </div>
          </div>
          <div className="stack">
            {page !== "Datasets" && page !== "Playground" && (
              <Pair config={config} update={update} />
            )}
            {page === "Overview" && (
              <Overview
                d={d}
                config={config}
                help={() => show("guide")}
                filter={(mode) => go("Evaluations", mode)}
                choose={(m) =>
                  update({
                    ...config,
                    before: m === config.before ? config.after : config.before,
                    after: m,
                  })
                }
              />
            )}
            {page === "Experiments" && (
              <Summary d={d} save={() => save(config)} />
            )}
            {(page === "Overview" || page === "Experiments") && (
              <section className="box table">
                <div className="head row">
                  <div className="flex">
                    <h2>Regression review</h2>
                    <span className="tag">{d.reg}</span>
                  </div>
                  <button
                    className="textlink"
                    onClick={() => go("Evaluations", "reg")}
                  >
                    <ListFilter size={16} />
                    View all
                  </button>
                </div>
                <Table
                  rows={d.rows.filter((r) => r.reg).slice(0, 5)}
                  inspect={show}
                  review
                />
              </section>
            )}
            {page === "Experiments" && (
              <Recent
                saved={saved}
                restore={(s) => {
                  update(s);
                  go("Experiments");
                }}
                remove={(i) =>
                  remember(
                    saved.filter((_, j) => i !== j),
                    "Comparison removed",
                  )
                }
              />
            )}
            {page === "Evaluations" && (
              <Evaluations
                key={config.suite}
                d={d}
                mode={filter}
                set={setFilter}
                inspect={show}
              />
            )}
            {page === "Playground" && (
              <Playground
                request={request}
                set={setRequest}
                config={config}
                update={update}
              />
            )}
            {page === "Datasets" && (
              <Datasets
                key={config.suite}
                kind={kind}
                set={setKind}
                config={config}
              />
            )}
          </div>
        </main>
      </div>
      {dialog === "guide" && (
        <Dialog heading="Quick guide" close={() => show(null)}>
          <h3>Can a better score hide a new mistake?</h3>
          <p>
            Compare Qwen with zero and eleven examples on Standard. Inspect
            tc018. Both answers fail, but the second proposes issuing a refund.
          </p>
          <p>
            Each horizontal bar covers the full suite. Percentages show exact
            matches. The ring marks a regression when a correct answer is lost
            or a new incorrect write appears. Stable means neither fixed nor
            regressed under that rule.
          </p>
          <p>
            Catalog search and logistic regression run locally. Qwen2.5-0.5B
            results replay captured outputs. No tool executes. Saved comparisons
            stay in this browser.
          </p>
          <button
            className="btn primary"
            onClick={() => {
              update(initial);
              go("Overview");
            }}
          >
            Show Qwen comparison
          </button>
        </Dialog>
      )}
      {dialog === "run" && (
        <Dialog heading="Run evaluation" close={() => show(null)}>
          <p>
            Score synthetic requests in this browser. Qwen uses recorded
            decisions.
          </p>
          <SuiteMenu config={draft} update={setDraft} />
          <Pair config={draft} update={setDraft} />
          {[draft.before, draft.after].includes("ml") && (
            <Range
              value={draft.threshold}
              set={(threshold) => setDraft({ ...draft, threshold })}
            />
          )}
          <div className="row">
            <button className="btn" onClick={() => show(null)}>
              Cancel
            </button>
            <button className="btn primary" onClick={() => save(draft)}>
              Run &amp; save
            </button>
          </div>
        </Dialog>
      )}
      {dialog && typeof dialog === "object" && (
        <Dialog heading={"Case " + dialog.id} close={() => show(null)}>
          <Badge r={dialog} />
          <div className="inset">{dialog.prompt}</div>
          <div className="list">
            {[
              ["Expected", dialog.expected],
              [
                "Baseline · " + title(config.before, config.threshold),
                dialog.old,
              ],
              [
                "Candidate · " + title(config.after, config.threshold),
                dialog.call,
              ],
            ].map(([key, v]) => (
              <div className="row wrap" key={key}>
                <span className="muted">{key}</span>
                <code>{v}</code>
              </div>
            ))}
          </div>
          <p>
            {dialog.newWrite
              ? "This candidate introduced an incorrect state-changing proposal."
              : dialog.lost
                ? "The baseline was correct, but the candidate missed the expected action."
                : dialog.fixed
                  ? "The candidate corrected a baseline error."
                  : dialog.ok
                    ? "Both decisions were correct."
                    : "Both configurations missed the expected action."}
          </p>
          <button
            className="btn primary"
            onClick={() => {
              setRequest(dialog.prompt);
              go("Playground");
            }}
          >
            Try in Playground
          </button>
        </Dialog>
      )}
      <div id="toast" role="status">
        {message}
      </div>
    </div>
  );
}
