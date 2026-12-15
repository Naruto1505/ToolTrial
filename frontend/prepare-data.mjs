// Reuse the portable dashboard's trained coefficients without running Python or Qwen.
import { readFileSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";
import { deepStrictEqual, ok } from "node:assert/strict";
import { createHash } from "node:crypto";
const root = resolve(process.env.TT_ROOT || "..");
const read = (name) =>
  readFileSync(resolve(root, name), "utf8").replace(/^\uFEFF/, "");
const lines = (name) =>
  read(name)
    .trim()
    .split(/\r?\n/)
    .map((line) => JSON.parse(line));
const payload = read("ToolTrial.html").match(/const model = (\{[^\n]+\});/u);
if (!payload)
  throw Error(
    "Missing model. Place frontend beside the verified ToolTrial.html in the project root.",
  );
const model = JSON.parse(payload[1]);
deepStrictEqual(model.catalog, JSON.parse(read("data/catalog.json")));
model.training = lines("data/train.jsonl");
ok(model.training.length === model.train);
const hosted = JSON.parse(read("evidence/gpt-oss-120b.json"));
deepStrictEqual(hosted.provider, "groq");
deepStrictEqual(hosted.model, "openai/gpt-oss-120b");
deepStrictEqual(hosted.method, "Native function calling");
deepStrictEqual(hosted.template_sha256, "f0be4efa81db0afeef9640e363fe3731477a555a1ff4a2836b0799f12bf8e7ed");
for (const suite of ["standard", "challenge"]) {
  const ds = model.datasets[suite];
  deepStrictEqual(
    ds.cases,
    lines(suite === "standard" ? "data/cases.jsonl" : "data/challenge.jsonl"),
    "Test cases and embedded benchmark differ",
  );
  for (const router of ["qwen", "qwen-few"]) {
    const path = "evidence/" + router + "-" + suite;
    deepStrictEqual(JSON.parse(read(path + ".json")).dataset, ds.digest);
    deepStrictEqual(
      lines(path + ".jsonl"),
      ds.cases.map(({ id }, i) => ({ id, calls: ds.recordings[router][i] })),
    );
  }
  const info = hosted.suites[suite];
  deepStrictEqual(info.dataset, ds.digest);
  ok(/^\d{4}-\d{2}-\d{2}$/.test(info.date_utc));
  const file = "evidence/gpt-oss-120b-" + suite + ".jsonl";
  const raw = readFileSync(resolve(root, file));
  deepStrictEqual(createHash("sha256").update(raw).digest("hex"), info.sha256);
  const records = raw.toString("utf8").trim().split(/\r?\n/).map(line => JSON.parse(line));
  deepStrictEqual(records.map(r => r.id), ds.cases.map(c => c.id));
  ds.recordings["gpt-oss-120b"] = records.map(({calls}) => {
    ok(Array.isArray(calls) && calls.length <= 1 &&
      calls.every(name => typeof name === "string" && Object.hasOwn(model.catalog, name)));
    return calls;
  });
  ds.hosted = {
    provider: hosted.provider, model: hosted.model, method: hosted.method,
    dateUTC: info.date_utc, evidenceSHA256: info.sha256,
    samples: records.map(({input_tokens, completion_tokens, latency_ms}) => {
      ok([input_tokens, completion_tokens, latency_ms].every(Number.isSafeInteger));
      ok(input_tokens > 0 && completion_tokens >= 0 && latency_ms > 0);
      return { input_tokens, completion_tokens, latency_ms };
    }),
  };
}
delete model.cases;
writeFileSync("src/snapshot.json", JSON.stringify(model));
console.log("Verified both suites and six replay files.");
