# ToolTrial TT-002B · React workspace

This is an additive frontend for the verified ToolTrial v2 repository. Place this entire folder at the project root, beside ToolTrial.html, data, evidence and tooltrial. The existing FastAPI UI and portable HTML remain available. Do not replace the project or overwrite an existing frontend folder.

## Local development

Use Node 22.12+ or Node 24 LTS and npm. The package declares supported runtime versions. Tested on Node 24.24.0 on Linux. From frontend in PowerShell, use the following commands.

```powershell
npm.cmd ci
npm.cmd test
npm.cmd run build
..\.venv\Scripts\python.exe verify-parity.py
npm.cmd run dev
```

Visit the loopback address printed by Vite, normally http://127.0.0.1:5173. The verified API can continue running on port 8011. Stop Vite with Ctrl+C. The dev server and production build need no API key, backend, Docker or LLM. Installation needs network access. To test the production build, use npm.cmd run preview after building. Use the existing portable HTML if you want a single file that opens offline.

## How data gets into the app

prepare-data.mjs reads the JSON object embedded in the verified portable export without executing the HTML. It checks the tool catalog, both labeled suites, replay fingerprints and 208 recorded decisions against the original files. It also reads training prompts for the dataset view. It writes only the ignored src/snapshot.json. A mismatch stops the build. To change the benchmark, regenerate the portable export through the existing Python project and review the evidence separately. Never edit the generated snapshot to fix failed tests.

src/engine.ts performs TF-IDF similarity, logistic classification and case-level regression analysis in the browser. Run verify-parity.py with the project's Python environment to compare both suites across 79 thresholds against the Python engine. parity.mjs transpiles the TypeScript classifier in memory for this check.

## Scope

- React 19, strict TypeScript, Vite, Tailwind utilities, custom CSS matching TT-002A, Lucide icons and locally packaged fonts.
- Overview, Playground, Evaluations, Experiments and Datasets share the same selected suite and model settings. Native SVG and CSS draw the decision chart and stacked bars. No chart or additional component library is required.
- Selecting Run evaluation compares local scores or recorded Qwen outputs. It cannot make fresh Qwen calls. Custom requests run in the browser. No proposed tool executes.
- Comparison settings persist in browser storage, scoped to this origin and dataset fingerprint. They do not sync with SQLite or PostgreSQL. Export JSON includes the current comparison or active dataset or request. Do not export sensitive text.
- Unit and component tests use Vitest and jsdom. They do not validate actual browser layout. Confirm 390 px and desktop layouts on Windows before merging. The build may report that Vite ignores Lucide's use-client directives.

## Next integration boundary

The React implementation is separate from the deployed TT-002A prototype and the original FastAPI app. Keep the standalone HTML working. Future API integration should distinguish browser-local history from server-backed history, preserve the dataset fingerprint check and verify offline behavior. Future live inference must be explicit and server-side.
