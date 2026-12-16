import { useState } from "react";
import { Search, Trash2, History, Save } from "lucide-react";
import { Range, Select, Table } from "./components";
import {
  type performanceFor,
  filters,
  catalog,
  datasets,
  training,
  title,
  type Saved,
  type Config,
  type Comparison,
  type Filter,
  type Decision,
} from "./engine";
export const examples = [
  "Has the money made it back to my card yet?",
  "Please cancel order 7741.",
  "Translate “open a support ticket” into Spanish.",
];
export function Playground({
  request,
  result,
  connected,
  failed,
  set,
  config,
  update,
}: {
  request: string;
  result?: import("./api").Prediction;
  connected: boolean;
  failed: boolean;
  set: (s: string) => void;
  config: Config;
  update: (c: Config) => void;
}) {
  const q = result, prediction = q?.prediction ?? "none";
  return (
    <>
      <div className="split">
        <section className="box pad stack">
          <h2>Support request</h2>
          <textarea
            aria-label="Support request"
            maxLength={1000}
            value={request}
            onChange={(e) => set(e.target.value)}
          />
          <div className="flex wrap">
            {["Refund lookup", "Cancel order", "Quoted action"].map((n, i) => (
              <button key={i} className="btn" onClick={() => set(examples[i])}>
                {n}
              </button>
            ))}
          </div>
          <div className="rule" />
          <Range
            value={config.threshold}
            set={(threshold) => update({ ...config, threshold })}
          />
          <p className="small">
            Changes apply to the adjustable classifier across this session. The
            read threshold stays at 0.22.
          </p>
        </section>
        <section className="box pad" aria-live="polite">
          {!request.trim() ? (
            <div className="empty">Enter a request.</div>
          ) : !q ? (
            <div className="empty">{failed ? "Python prediction unavailable." : "Waiting for Python prediction…"}</div>
          ) : (
            <div className="stack">
              <div className="row">
                <h2>Classifier decision · {connected ? "Python" : "Browser"}</h2>
                <span
                  className={
                    "chip " +
                    (catalog[prediction]?.[0] === "write" ? "bad" : "acc")
                  }
                >
                  {catalog[prediction]?.[0] ?? "Abstain"}
                </span>
              </div>
              <div className="inset">
                <code className="acc">
                  {prediction === "none" ? "No tool" : prediction}
                </code>
                <p className="subtitle">
                  {prediction !== q.scores[0].name
                    ? "Top score below threshold."
                    : prediction === "none" ? "The classifier selected no tool." : "No action runs."}
                </p>
              </div>
              <h3>Top model scores</h3>
              <div className="list">
                {q.scores.slice(0, 4).map(({ name, score }) => (
                  <div key={name}>
                    <div className="row mb-1">
                      <code>{name}</code>
                      <code>{score.toFixed(3)}</code>
                    </div>
                    <div className="lightbar">
                      <i style={{ width: score * 100 + "%" }} />
                    </div>
                  </div>
                ))}
              </div>
              <p className="small">Scores are uncalibrated.</p>
              <div className="rule" />
              <div className="row wrap small">
                Catalog search <code>{q.search}</code>
              </div>
            </div>
          )}
        </section>
      </div>
      <section className="box pad">
        <h2>What runs here?</h2>
        <p className="subtitle">
          {connected ? "FastAPI receives your request for Python classification and catalog search."
            : "Classification and catalog search run in this browser."}
          {" "}GPT-OSS and Qwen use recorded benchmark outputs only. No tool executes.
        </p>
      </section>
    </>
  );
}
function SearchBox({
  query,
  set,
}: {
  query: string;
  set: (q: string) => void;
}) {
  return (
    <label className="search">
      <Search size={17} />
      <input
        aria-label="Search"
        type="search"
        placeholder="Search by request, ID or tool"
        value={query}
        onChange={(e) => set(e.target.value)}
      />
    </label>
  );
}
export function Evaluations({
  d,
  mode,
  set,
  inspect,
}: {
  d: Comparison;
  mode: Filter;
  set: (f: Filter) => void;
  inspect: (r: Decision) => void;
}) {
  const [q, search] = useState("");
  const rows = d.rows.filter(
    (r) =>
      (mode === "all" || r[mode]) &&
      [r.id, r.prompt, r.expected, r.call, r.old]
        .join(" ")
        .toLowerCase()
        .includes(q.toLowerCase().trim()),
  );
  return (
    <div className="box table">
      <div className="row head">
        <SearchBox query={q} set={search} />
        <Select
          name="Outcome"
          options={Object.keys(filters) as Filter[]}
          label={(k) => filters[k]}
          value={mode}
          onChange={set}
        />
        <span className="tag">{rows.length} {rows.length === 1 ? "result" : "results"}</span>
      </div>
      <Table rows={rows} inspect={inspect} />
    </div>
  );
}
export const kinds = {
  cases: "Evaluation cases",
  training: "Training prompts",
  tools: "Tool catalog",
};
export type Kind = keyof typeof kinds;
export function Datasets({
  config,
  kind,
  set,
}: {
  config: Config;
  kind: Kind;
  set: (k: Kind) => void;
}) {
  const [q, search] = useState("");
  const rows = (
    kind === "tools"
      ? Object.entries(catalog).map(([id, [expected, prompt]]) => ({
          id,
          prompt,
          expected,
        }))
      : kind === "training"
        ? training
        : datasets[config.suite].cases
  ).filter((r) =>
    [r.id, r.expected, r.prompt]
      .join(" ")
      .toLowerCase()
      .includes(q.trim().toLowerCase()),
  );
  return (
    <section className="box table">
      <div className="row head">
        <Select
          name="Dataset"
          options={Object.keys(kinds) as Kind[]}
          value={kind}
          onChange={(k) => {
            set(k);
            search("");
          }}
          label={(k) => kinds[k]}
        />
        <SearchBox query={q} set={search} />
        <span className="tag">{rows.length} {rows.length === 1 ? "result" : "results"}</span>
      </div>
      <div className="dataRow dataHead">
        <span>{kind === "tools" ? "Tool" : "Case ID"}</span>
        <span>{kind === "tools" ? "Description" : "Request"}</span>
        <span>{kind === "tools" ? "Action" : "Expected tool"}</span>
      </div>
      {rows.map((r) => (
        <div key={r.id} className="dataRow">
          <code className="muted">{r.id}</code>
          <span>{r.prompt}</span>
          <code className={r.expected === "write" ? "bad" : ""}>
            {r.expected}
          </code>
        </div>
      ))}
      {!rows.length && <div className="empty">No matches.</div>}
    </section>
  );
}
export function Summary({ d, save, disabled }: { d: Comparison; save: () => void; disabled?: boolean }) {
  return (
    <section className="box pad stack">
      <div className="row wrap">
        <h2>Experiment summary</h2>
        <span className={"chip " + (d.reg ? "bad" : "green")}>
          {d.reg ? "Review required" : "No regressions"}
        </span>
      </div>
      {(["correct", "wrong", "abstain"] as const).map((k, i) => (
        <div key={k} className="row">
          <span className="muted">
            {["Correct decisions", "Wrong writes", "Abstentions"][i]}
          </span>
          <span>
            {d.a[k]} → <b>{d.b[k]}</b>
          </span>
        </div>
      ))}
      <div className="row wrap">
        <span className="small">
          {d.fixed} fixed · {d.lost} lost correct · {d.newWrite} new wrong {d.newWrite === 1 ? "write" : "writes"}
        </span>
        <button className="btn" disabled={disabled} onClick={save}>
          <Save size={16} />
          Save comparison
        </button>
      </div>
    </section>
  );
}
export function Recent<T extends Saved>({
  saved,
  restore,
  remove,
  refresh,
}: {
  saved: T[];
  restore: (s: T) => void;
  remove?: (i: number) => void;
  refresh?: () => void;
}) {
  return (
    <section className="box table">
      <div className="row head">
        <h2>Saved comparisons</h2>
        {refresh ? <button className="textlink" onClick={refresh}>Server history · Refresh</button>
          : <small>This browser only</small>}
      </div>
      {saved.map((s, i) => (
        <div className="row under" key={s.at + "-" + i}>
          <button onClick={() => restore(s)}>
            <History size={17} />
            <span>
              {title(s.before, s.threshold)} vs {title(s.after, s.threshold)}
              <br />
              <small>
                {s.suite} · {new Date(s.at).toLocaleString()}
              </small>
            </span>
          </button>
          {remove && <button
            className="ic"
            aria-label="Remove comparison"
            onClick={() => remove(i)}
          >
            <Trash2 size={16} />
          </button>}
        </div>
      ))}
      {!saved.length && (
        <div className="empty">Save a comparison to revisit it here.</div>
      )}
    </section>
  );
}

export function RecordedMetrics({ stats }: { stats: ReturnType<typeof performanceFor> }) {
  const items = [
    ["Input tokens", stats.input],
    ["Completion tokens", stats.completion],
    ["Total tokens", stats.total],
    ["Tokens / request", stats.averageTokens],
    ["Requests", stats.count],
    ["Mean latency", stats.meanMs],
    ["Median latency", stats.medianMs],
    ["P95 latency", stats.p95Ms],
  ] as const;
  return (
    <section className="box pad stack performance" aria-label="Recorded performance">
      <div className="row wrap">
        <h2>GPT-OSS 120B · Recorded performance</h2>
        <span className="tag">{stats.suite} · {stats.dateUTC} UTC</span>
      </div>
      <p className="small">
        {stats.provider[0].toUpperCase() + stats.provider.slice(1)} · <code>{stats.model}</code> · {stats.method}
      </p>
      <dl>
        {items.map(([label, value]) => (
          <div key={label}>
            <dt className="small">{label}</dt>
            <dd className="mono">
              {value.toLocaleString("en-US", { maximumFractionDigits: 2 })}
              {label.endsWith("latency") && " ms"}
            </dd>
          </div>
        ))}
      </dl>
      <p className="small">Client request latency includes network time and excludes
        pauses between requests. P95 uses nearest rank. No live inference.</p>
    </section>
  );
}
