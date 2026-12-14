// Reuse the portable dashboard's trained coefficients without running Python or Qwen.
import { readFileSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";
import { deepStrictEqual, ok } from "node:assert/strict";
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
}
delete model.cases;
writeFileSync("src/snapshot.json", JSON.stringify(model));
console.log("Verified both suites and all four replay files.");
