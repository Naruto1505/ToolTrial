// Compile the tested engine entirely in memory. No Python or browser service needed here.
import ts from "typescript";
import fs from "node:fs";
const source = fs.readFileSync("src/engine.ts", "utf8");
const out = ts.transpileModule(source, {
  compilerOptions: {
    module: ts.ModuleKind.ESNext,
    target: ts.ScriptTarget.ES2022,
  },
}).outputText;
const [header, ...body] = out.split("\n");
if (!header.includes("snapshot.json")) throw Error("Unexpected engine import");
const code =
  "const model=" +
  fs.readFileSync("src/snapshot.json", "utf8") +
  ";\n" +
  body.join("\n");
const { run } = await import(
  "data:text/javascript;base64," + Buffer.from(code).toString("base64")
);
const data = {};
for (const suite of ["standard", "challenge"]) {
  data[suite] = Array.from({ length: 79 }, (_, i) =>
    run(suite, "ml", i + 22).rows.map((r) => r.call),
  );
}
console.log(JSON.stringify(data));
