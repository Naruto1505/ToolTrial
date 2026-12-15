import { expect, it } from "vitest";
import { spawnSync } from "node:child_process";
import { copyFileSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";

it("builds a minimal snapshot and rejects a changed recording before writing", () => {
  const cwd = mkdtempSync(join(tmpdir(), "tooltrial-snapshot-"));
  try {
    for (const dir of ["data", "evidence", "src"]) mkdirSync(join(cwd, dir));
    const files = ["ToolTrial.html", "data/catalog.json", "data/train.jsonl",
      "data/cases.jsonl", "data/challenge.jsonl", "evidence/gpt-oss-120b.json"];
    for (const suite of ["standard", "challenge"]) {
      for (const name of ["qwen", "qwen-few"]) {
        files.push(`evidence/${name}-${suite}.json`, `evidence/${name}-${suite}.jsonl`);
      }
      files.push(`evidence/gpt-oss-120b-${suite}.jsonl`);
    }
    for (const file of files) copyFileSync(resolve("..", file), join(cwd, file));
    const generate = () => spawnSync(process.execPath, [resolve("prepare-data.mjs")], {
      cwd, env: { ...process.env, TT_ROOT: cwd },
    });
    expect(generate().status).toBe(0);
    const snapshot = join(cwd, "src/snapshot.json");
    const data = JSON.parse(readFileSync(snapshot, "utf8"));
    for (const ds of Object.values(data.datasets)) {
      expect(ds.hosted.samples).toHaveLength(ds.cases.length);
      expect(ds.recordings["gpt-oss-120b"]).toHaveLength(ds.cases.length);
      expect(Object.keys(ds.hosted.samples[0]).sort()).toEqual([
        "completion_tokens", "input_tokens", "latency_ms",
      ]);
    }
    writeFileSync(snapshot, "unchanged");
    writeFileSync(join(cwd, "evidence/gpt-oss-120b-challenge.jsonl"), "{}\n");
    expect(generate().status).toBe(1);
    expect(readFileSync(snapshot, "utf8")).toBe("unchanged");
  } finally {
    rmSync(cwd, { recursive: true, force: true });
  }
}, 20000);
