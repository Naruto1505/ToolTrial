import { useRef, useEffect, type ReactNode } from "react";
import {
  ChevronDown,
  ChevronRight,
  CircleHelp,
  GitFork,
  Target,
  CircleMinus,
  TriangleAlert,
  ArrowUpDown,
  X,
} from "lucide-react";
import {
  datasets,
  methods,
  title,
  run,
  type Comparison,
  type Config,
  type Method,
  type Filter,
  type Decision,
} from "./engine";

export function Select<T extends string>({
  name,
  value,
  options,
  onChange,
  label,
}: {
  name: string;
  value: T;
  options: readonly T[];
  onChange: (key: T) => void;
  label?: (k: T) => string;
}) {
  return (
    <label className="select">
      <select
        aria-label={name}
        value={value}
        onChange={(e) => onChange(e.target.value as T)}
      >
        {options.map((k) => (
          <option key={k} value={k}>
            {label ? label(k) : k}
          </option>
        ))}
      </select>
      <ChevronDown size={15} />
    </label>
  );
}
export function SuiteMenu({
  config: c,
  update,
}: {
  config: Config;
  update: (c: Config) => void;
}) {
  return (
    <Select
      name="Test suite"
      value={c.suite}
      options={["standard", "challenge"] as const}
      label={(v) => (v === "standard" ? "Standard" : "Challenge") + " · " + datasets[v].cases.length}
      onChange={(suite) => update({ ...c, suite })}
    />
  );
}
export function Pair({
  config: c,
  update,
}: {
  config: Config;
  update: (c: Config) => void;
}) {
  const change = (side: "before" | "after", m: Method) => {
    const other = side === "before" ? "after" : "before";
    update({ ...c, [side]: m, [other]: c[other] === m ? c[side] : c[other] });
  };
  const pick = (side: "before" | "after") => (
    <Select
      name={side === "before" ? "Baseline" : "Candidate"}
      options={methods}
      label={(m) => title(m, c.threshold)}
      value={c[side]}
      onChange={(m) => change(side, m)}
    />
  );
  return (
    <div className="row wrap compareStrip">
      <div className="flex wrap">
        <span className="small">Baseline</span>
        {pick("before")}
        <span className="small">Candidate</span>
        {pick("after")}
      </div>
      <button
        className="textlink"
        aria-label="Swap models"
        onClick={() => update({ ...c, after: c.before, before: c.after })}
      >
        <ArrowUpDown size={16} />
        Swap
      </button>
    </div>
  );
}
export function Range({
  value,
  set,
}: {
  value: number;
  set: (n: number) => void;
}) {
  return (
    <label className="range">
      <span className="row">
        Write threshold <code className="acc">{(value / 100).toFixed(2)}</code>
      </span>
      <input
        aria-label="Write threshold"
        type="range"
        min="22"
        max="100"
        value={value}
        onChange={(e) => set(Number(e.target.value))}
      />
      <span className="row small">
        <span>More calls · 0.22</span>
        <span>Fewer writes · 1.00</span>
      </span>
    </label>
  );
}
export function Badge({ r }: { r: Decision }) {
  const name = r.newWrite
    ? "New wrong write"
    : r.lost
      ? "Lost correct"
      : r.fixed
        ? "Fixed"
        : r.ok
          ? "Correct"
          : r.write
            ? "Wrong write"
            : r.empty
              ? "Missed call"
              : "Incorrect read";
  return (
    <span
      className={
        "chip " + (r.ok ? "green" : r.reg || r.write ? "bad" : "muted")
      }
    >
      {name}
    </span>
  );
}
export function Table({
  rows,
  inspect,
  review = false,
}: {
  rows: Decision[];
  inspect: (r: Decision) => void;
  review?: boolean;
}) {
  const first = review ? "Baseline" : "Expected";
  if (!rows.length)
    return (
      <div className="empty">
        {review ? "No new regressions." : "No matching cases."}
      </div>
    );
  return (
    <>
      <div className="tr th">
        <span>Request</span>
        <span>{first}</span>
        <span>Candidate</span>
        <span>Outcome</span>
      </div>
      {rows.map((r) => (
        <button className="tr" key={r.id} onClick={() => inspect(r)}>
          <span className="request">
            <code>{r.id}</code>
            {r.prompt}
          </span>
          <span>
            <span className="mobLabel">{first}</span>
            <code>{review ? r.old : r.expected}</code>
          </span>
          <span>
            <span className="mobLabel">Candidate</span>
            <code>{r.call}</code>
          </span>
          <Badge r={r} />
          <ChevronRight size={15} />
        </button>
      ))}
    </>
  );
}
export function Dialog({
  heading,
  children,
  close,
}: {
  heading: string;
  children: ReactNode;
  close: () => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const el = ref.current!;
    el.showModal();
    return () => el.close();
  }, []);
  return (
    <dialog ref={ref} aria-label={heading} onCancel={close}>
      <div className="row head">
        <h2>{heading}</h2>
        <button aria-label="Close" className="ic" onClick={close}>
          <X size={17} />
        </button>
      </div>
      <section className="stack pad">{children}</section>
    </dialog>
  );
}
const mark = (color: string, label: string) => (
  <span className="key">
    <i className="mark" style={{ background: "var(--" + color + ")" }} />
    {label}
  </span>
);
export function Overview({
  d,
  chart,
  config: c,
  filter,
  choose,
  help,
}: {
  d: Comparison;
  chart?: import("./api").Chart;
  config: Config;
  filter: (key: Filter) => void;
  choose: (m: Method) => void;
  help: () => void;
}) {
  const { a, b } = d;
  const identical = d.rows.filter(r => r.stable && r.old === r.call).length;
  const delta = (n: number) => (n > 0 ? "+" + n : String(n));
  const stats: [
    Filter,
    string,
    typeof Target,
    string,
    string | number,
    string,
    string,
  ][] = [
    [
      "ok",
      "Accuracy",
      Target,
      "acc",
      b.accuracy.toFixed(1) + "%",
      delta(+(b.accuracy - a.accuracy).toFixed(1)) + " pp",
      b.correct + "/" + b.total + " vs " + a.correct + "/" + a.total,
    ],
    [
      "write",
      "Wrong writes",
      TriangleAlert,
      "bad",
      b.wrong,
      delta(b.wrong - a.wrong),
      "vs " + a.wrong + " before",
    ],
    [
      "empty",
      "Abstentions",
      CircleMinus,
      "muted",
      b.abstain,
      "",
      b.rows.filter((r) => r.empty && !r.ok).length +
        (b.rows.filter((r) => r.empty && !r.ok).length === 1 ? " missed call" : " missed calls"),
    ],
    [
      "reg",
      "Regressions",
      GitFork,
      "bad",
      d.reg,
      "",
      d.newWrite + (d.newWrite === 1 ? " new wrong write" : " new wrong writes"),
    ],
  ];
  const groups: [Filter, string, string, number][] = [
    ["fixed", "green", "Fixed", d.fixed],
    ["reg", "bad", "Regressed", d.reg],
    ["stable", "track", "Stable grade", d.stable],
  ];
  return (
    <>
      <div className="metrics">
        {stats.map(([key, label, Icon, tone, value, diff, hint]) => (
          <button key={key} className="box stat" onClick={() => filter(key)}>
            <span className="row">
              {label}
              <Icon className={tone} size={19} />
            </span>
            <div className="value">{value}</div>
            <span
              className={
                "change " +
                ((key === "ok" ? b.correct - a.correct : a.wrong - b.wrong) > 0
                  ? "green"
                  : (key === "ok" ? b.correct - a.correct : a.wrong - b.wrong) <
                      0
                    ? "bad"
                    : "muted")
              }
            >
              {diff}
            </span>{" "}
            <span className="sub">{hint}</span>
          </button>
        ))}
      </div>
      <div className="split">
        <section className="box">
          <div className="row head">
            <h2>Model comparison</h2>
            <button className="ic" aria-label="Explain charts" onClick={help}>
              <CircleHelp size={17} />
            </button>
          </div>
          <div className="legend" style={{ padding: "0 21px 5px" }}>
            {mark("bar", "Correct")}
            {mark("bad", "Wrong write")}
            {mark("track", "Other error")}
          </div>
          <div className="plot">
            {methods.map((m) => {
              const r = chart ? chart[m] : run(c.suite, m, c.threshold);
              return (
                <button
                  key={m}
                  className={"barRow " + (m === c.after ? "on" : "")}
                  onClick={() => choose(m)}
                  title={r.correct + " correct, " + r.wrong + " wrong writes"}
                >
                  <span>{title(m, c.threshold)}</span>
                  <span className="bar">
                    {[r.correct, r.wrong, r.other].map((v, i) =>
                      v > 0 ? (
                        <i
                          key={i}
                          style={{
                            flex: v,
                            background:
                              "var(--" + ["bar", "bad", "track"][i] + ")",
                          }}
                        />
                      ) : null,
                    )}
                  </span>
                  <span className="mono">{r.accuracy.toFixed(1)}%</span>
                </button>
              );
            })}
          </div>
        </section>
        <section className="box ringBox">
          <div className="row head">
            <h2>Decision changes</h2>
            <button className="ic" aria-label="Explain changes" onClick={help}>
              <CircleHelp size={17} />
            </button>
          </div>
          <div className="ringBlock">
            <div className="decisionRing">
              <svg
                viewBox="0 0 120 120"
                fill="none"
                strokeWidth="13"
                style={{ transform: "rotate(-90deg)" }}
                aria-hidden="true"
              >
                {groups.map(([key, color, , v], i) => {
                  const p = (v * 100) / b.total,
                    offset =
                      (groups.slice(0, i).reduce((n, g) => n + g[3], 0) * 100) /
                      b.total;
                  return v ? (
                    <circle
                      key={key}
                      cx="60"
                      cy="60"
                      r="49"
                      pathLength="100"
                      stroke={"var(--" + color + ")"}
                      strokeDasharray={(p === 100 ? 100 : p - 0.75) + " 100"}
                      strokeDashoffset={-offset}
                    />
                  ) : null;
                })}
              </svg>
              <div className="center">
                <b>{b.total}</b>
                <small>cases</small>
              </div>
            </div>
            <div className="counts">
              {groups.map(([key, color, n, v]) => (
                <button key={key} onClick={() => filter(key)}>
                  {mark(color, n)}
                  <b>{v}</b>
                </button>
              ))}
            </div>
          </div>
          <p className="small stableNote">
            Stable grade · {identical} identical predictions, {d.stable - identical} changed
            without a fix or regression.
          </p>
          <div className="row bottom">
            <span>Correct decisions</span>
            <b className={b.correct >= a.correct ? "green" : "bad"}>
              {delta(b.correct - a.correct)} net
            </b>
          </div>
        </section>
      </div>
    </>
  );
}
