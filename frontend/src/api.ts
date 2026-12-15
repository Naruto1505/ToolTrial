import { datasets, hosted, methods, tools, type Config, type Method, type Comparison } from "./engine";

export class Incompatible extends Error {}
function check(ok: unknown): asserts ok {
  if (!ok) throw new Incompatible("Check the server version and benchmark files.");
}
function object(x: unknown): Record<string, unknown> {
  check(x && typeof x === "object" && !Array.isArray(x));
  return x as Record<string, unknown>;
}
function id(x: unknown) {
  check(typeof x === "string" && /^[a-f0-9]{32}$/.test(x));
  return x;
}
function count(x: unknown) {
  check(typeof x === "number" && Number.isSafeInteger(x) && x >= 0);
  return x;
}
async function request(path: string, signal: AbortSignal, body?: unknown): Promise<unknown> {
  const timeout = AbortSignal.timeout(15000);
  try {
    const res = await fetch("/api" + path, {
      signal: AbortSignal.any([signal, timeout]), cache: "no-store",
      ...(body ? {method: "POST", headers: {"Content-Type":"application/json"}, body: JSON.stringify(body)} : {}),
    });
    if ([409, 422, 404].includes(res.status)) throw new Incompatible(
      res.status === 409 ? "Dataset or comparison conflict." : "Incompatible API or invalid request.");
    if (!res.ok) throw new Error();
    check(res.headers.get("content-type")?.includes("application/json"));
    return await res.json();
  } catch (e) {
    if (e instanceof Incompatible) throw e;
    throw new Error(timeout.aborted ? "FastAPI timed out." : "Check FastAPI and the proxy.");
  }
}

export async function health(signal: AbortSignal) {
  const x = object(await request("/capabilities", signal));
  const suites = object(x.suites);
  check(x.version === 1 && (x.backend === "sqlite" || x.backend === "postgresql"));
  const routers = x.routers;
  check(Array.isArray(routers) && ["ml","search","qwen","qwen-few",hosted].every(k => routers.includes(k)));
  check(suites.standard === datasets.standard.digest && suites.challenge === datasets.challenge.digest);
  return x.backend === "sqlite" ? "SQLite" : "PostgreSQL";
}

export function probability(t: number) {
  check(Number.isInteger(t) && t >= 22 && t <= 100);
  return t / 100;
}
export function method(m: Method) {
  return m === "few" ? "qwen-few" : m;
}
export function wire(c: Config) {
  return {suite:c.suite, digest:datasets[c.suite].digest, before:method(c.before),
          after:method(c.after), threshold:probability(c.threshold)};
}
export function validConfig(c: Config) {
  return methods.includes(c.before) && methods.includes(c.after) && c.before !== c.after &&
    ["standard","challenge"].includes(c.suite) && Number.isInteger(c.threshold) &&
    c.threshold >= 22 && c.threshold <= 100;
}
function config(value: unknown): Config {
  const x = object(value);
  const before = methods.find(m => method(m) === x.before);
  const after = methods.find(m => method(m) === x.after);
  check(before && after && before !== after && typeof x.threshold === "number");
  check(x.suite === "standard" || x.suite === "challenge");
  const threshold = Math.round(x.threshold * 100);
  check(probability(threshold) === x.threshold && datasets[x.suite].digest === x.digest);
  return {before, after, threshold, suite:x.suite};
}
function saved(value: unknown) {
  const x = object(value);
  const c = config(x.config);
  check(typeof x.created_at === "string" && Number.isFinite(Date.parse(x.created_at)));
  return {...c, digest:datasets[c.suite].digest, at:Date.parse(x.created_at),
    id:id(x.id), baseline:id(x.baseline), candidate:id(x.candidate), trace:id(x.trace_id)};
}
export type ServerEntry = ReturnType<typeof saved>;
export async function history(signal: AbortSignal) {
  const rows = await request("/comparisons", signal);
  check(Array.isArray(rows));
  return rows.map(saved);
}

function proposal(x: unknown) {
  const calls = object(x).calls;
  check(Array.isArray(calls) && (calls.length === 0 ||
    (calls.length === 1 && typeof calls[0] === "string" && tools.includes(calls[0]))));
  return (calls[0] ?? "none") as string;
}
export async function predict(prompt: string, t: number, signal: AbortSignal) {
  check(prompt.trim() && prompt.length <= 1000);
  const response = object(await request("/predict", signal, {prompt, threshold:probability(t)}));
  function scores(value: unknown, names: string[]) {
    const raw = object(object(value).scores);
    return names.map(name => {
      const score = raw[name];
      check(typeof score === "number" && Number.isFinite(score) && score >= 0 && score <= 1.000001);
      return {name, score};
    }).sort((a,b) => b.score-a.score);
  }
  scores(response.search, tools);
  return {scores:scores(response.ml, [...tools, "none"]), search:proposal(response.search),
    prediction:proposal(response.ml)};
}
export type Prediction = Awaited<ReturnType<typeof predict>>;

function summary(value: unknown, size: number) {
  const x = object(value);
  const correct = count(x.correct), wrong = count(x.wrong_writes), abstain = count(x.abstained);
  check(x.total === size && correct + wrong <= size && abstain <= size && x.unknown === 0);
  return {correct, wrong, abstain, total:size, other:size-correct-wrong, accuracy:100*correct/size};
}
export type Chart = Record<Method, ReturnType<typeof summary>>;
export type Result = {d:Comparison; chart:Chart; saved?:ServerEntry};

export function decode(value: unknown, c:Config, key?:string): Result {
  const x = object(value), ds = datasets[c.suite];
  check(JSON.stringify(wire(config(x.config))) === JSON.stringify(wire(c)));
  const meta = key ? saved(x) : undefined;
  check(meta?.id === key);
  const raw = object(x.chart);
  const chart = {} as Chart;
  for (const m of methods) chart[m] = summary(raw[method(m)], ds.cases.length);

  function report(value:unknown, m:Method) {
    const r = object(value);
    check(r.digest === ds.digest && Array.isArray(r.rows) && r.rows.length === ds.cases.length);
    const byId = new Map(r.rows.map(item => {
      const row = object(item);
      return [row.id, row];
    }));
    const rows = ds.cases.map((item, i) => {
      const row = byId.get(item.id);
      check(row && row.expected === item.expected && row.prompt === item.prompt &&
        typeof row.ok === "boolean" && typeof row.wrong_write === "boolean");
      const call = proposal(row);
      if (m === hosted) check(call === (ds.recordings[hosted][i][0] ?? "none"));
      return {...item, call, ok:row.ok, write:row.wrong_write, empty:call === "none"};
    });
    const stats = summary(r.summary, rows.length);
    check(JSON.stringify(stats) === JSON.stringify(chart[m]) &&
      stats.correct === rows.filter(r=>r.ok).length && stats.wrong === rows.filter(r=>r.write).length &&
      stats.abstain === rows.filter(r=>r.empty).length);
    return {...stats, rows};
  }
  const a = report(x.a,c.before), b = report(x.b,c.after);
  const old = new Map(a.rows.map(r => [r.id,r]));
  const diff = object(x.changes);
  function ids(list:unknown) {
    check(Array.isArray(list) && list.every(k=>old.has(k)) && new Set(list).size === list.length);
    return new Set<string>(list);
  }
  const fixed = ids(diff.fixed), reg = ids(diff.regressions), writes = ids(diff.new_wrong_writes);
  const rows = b.rows.map(r => {
    const prev = old.get(r.id)!;
    return {...r, old:prev.call, lost:prev.ok && !r.ok, errors:!r.ok, fixed:fixed.has(r.id),
      reg:reg.has(r.id), newWrite:writes.has(r.id), stable:!reg.has(r.id) && !fixed.has(r.id)};
  });
  const lost = rows.filter(r=>r.lost).length;
  check(diff.correct_delta === b.correct-a.correct && fixed.size-lost === diff.correct_delta);
  return {chart, saved:meta, d:{a,b,rows,reg:reg.size,lost,fixed:fixed.size,
    stable:rows.filter(r=>r.stable).length,newWrite:writes.size}};
}

export async function evaluate(c: Config, signal: AbortSignal, restoreId?: string) {
  const raw = restoreId ? await request("/comparisons/"+id(restoreId), signal)
    : await request("/comparisons/preview", signal, wire(c));
  return decode(raw,c,restoreId);
}
export async function savePair(c: Config, key:string, signal:AbortSignal) {
  return decode(await request("/comparisons", signal, {...wire(c), id:key}),c,key);
}
