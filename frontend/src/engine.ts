import model from "./snapshot.json";
export const hosted = "gpt-oss-120b";
export const methods = ["search", "base", "ml", "qwen", "few", hosted] as const;
export type Method = (typeof methods)[number];
export type Suite = "standard" | "challenge";
export type Config = {
  suite: Suite;
  before: Method;
  after: Method;
  threshold: number;
};
export type Saved = Config & { at: number; digest: string };
export const initial: Config = {
  suite: "standard",
  before: "ml",
  after: hosted,
  threshold: 45,
};
export const qwenDemo: Config = { ...initial, before: "qwen", after: "few" };
export const tools = Object.keys(model.catalog);
export const catalog: Record<string, string[]> = model.catalog;
export const { training, datasets } = model;
export function title(m: Method, t: number) {
  return {
    search: "Catalog search",
    base: "Classifier · 0.22",
    ml: "Classifier · " + (t / 100).toFixed(2),
    qwen: "Qwen · 0-shot",
    few: "Qwen · 11-shot",
    [hosted]: "GPT-OSS 120B",
  }[m];
}
const vocab = new Map(model.vocab.map((w, i) => [w, i]));
function vector(text: string) {
  const words = Array.from(text.toLowerCase().match(/[a-z0-9]+/g) ?? []);
  const counts = new Map<number, number>();
  const add = (s: string) => {
    const i = vocab.get(s);
    if (i !== undefined) counts.set(i, (counts.get(i) ?? 0) + 1);
  };
  words.forEach((w, j) => {
    add(w);
    if (j) add(words[j - 1] + " " + w);
    const p = "^" + w + "$";
    for (let i = 0; i < w.length; i++) add("#" + p.slice(i, i + 3));
  });
  const features = [...counts].map(([i, n]) => [i, n * model.idf[i]]);
  const norm = Math.sqrt(features.reduce((s, [, v]) => s + v * v, 0)) || 1;
  return features.map(([i, v]) => [i, v / norm]);
}
export function rank(text: string) {
  const x = vector(text);
  const dot = (weights: number[]) =>
    x.reduce((s, [i, v]) => s + weights[i] * v, 0);
  const logits = model.weights.map((w, i) => dot(w) + model.bias[i]);
  const exp = logits.map((n) => Math.exp(n - Math.max(...logits)));
  const total = exp.reduce((a, b) => a + b);
  const scores = model.classes
    .map((name, i) => ({ name, score: exp[i] / total }))
    .sort((a, b) => b.score - a.score);
  const sim = model.docs.map(dot);
  const max = Math.max(...sim);
  return {
    scores,
    search: max >= model.similarity ? tools[sim.indexOf(max)] : "none",
  };
}
export function choose(r: ReturnType<typeof rank>, t: number) {
  const top = r.scores[0];
  const cutoff = catalog[top.name]?.[0] === "write" ? t / 100 : model.floor;
  return top.score >= cutoff ? top.name : "none";
}
const cache = new Map<Suite, ReturnType<typeof rank>[]>();
export function run(suite: Suite, m: Method, t: number) {
  const ds = datasets[suite];
  if (!cache.has(suite))
    cache.set(
      suite,
      ds.cases.map((r) => rank(r.prompt)),
    );
  const ranks = cache.get(suite)!;
  const rows = ds.cases.map((r, i) => {
    const call =
      m === "few" || m === "qwen" || m === hosted
        ? (ds.recordings[m === "few" ? "qwen-few" : m][i][0] ?? "none")
        : m === "search"
          ? ranks[i].search
          : choose(ranks[i], m === "base" ? 22 : t);
    const ok = call === r.expected;
    return {
      ...r,
      call,
      ok,
      write: !ok && catalog[call]?.[0] === "write",
      empty: call === "none",
    };
  });
  const correct = rows.filter((r) => r.ok).length,
    wrong = rows.filter((r) => r.write).length,
    total = rows.length;
  return {
    rows,
    correct,
    wrong,
    total,
    other: total - correct - wrong,
    abstain: rows.filter((r) => r.empty).length,
    accuracy: (correct * 100) / total,
  };
}
export function compare(c: Config) {
  const a = run(c.suite, c.before, c.threshold),
    b = run(c.suite, c.after, c.threshold);
  const rows = b.rows.map((r, i) => {
    const old = a.rows[i];
    const fixed = r.ok && !old.ok,
      newWrite = r.write && !old.write,
      lost = old.ok && !r.ok,
      reg = lost || newWrite;
    return {
      ...r,
      old: old.call,
      fixed,
      newWrite,
      lost,
      reg,
      stable: !fixed && !reg,
      errors: !r.ok,
    };
  });
  const count = (key: "fixed" | "reg" | "lost" | "stable" | "newWrite") =>
    rows.filter((r) => r[key]).length;
  return {
    a,
    b,
    rows,
    reg: count("reg"),
    lost: count("lost"),
    fixed: count("fixed"),
    stable: count("stable"),
    newWrite: count("newWrite"),
  };
}
export type Comparison = ReturnType<typeof compare>;
export type Decision = Comparison["rows"][number];
export const filters = {
  all: "All outcomes",
  reg: "Regressions",
  newWrite: "New wrong writes",
  write: "Wrong writes",
  fixed: "Fixed cases",
  lost: "Lost correct calls",
  empty: "Abstentions",
  ok: "Correct",
  errors: "All errors",
  stable: "Stable grade",
};
export type Filter = keyof typeof filters;

export function performanceFor(suite: Suite) {
  const { samples, ...provenance } = datasets[suite].hosted;
  const count = samples.length;
  const times = samples.map(r => r.latency_ms).sort((a, b) => a - b);
  const input = samples.reduce((n, r) => n + r.input_tokens, 0);
  const completion = samples.reduce((n, r) => n + r.completion_tokens, 0);
  const total = input + completion;
  return {
    ...provenance, suite, count, input, completion, total,
    averageTokens: total / count,
    meanMs: times.reduce((a, b) => a + b, 0) / count,
    medianMs: (times[Math.floor((count - 1) / 2)] + times[Math.floor(count / 2)]) / 2,
    p95Ms: times[Math.ceil(0.95 * count) - 1],
  };
}
