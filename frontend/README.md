# ToolTrial React workspace

The React dashboard shares the benchmark with the original FastAPI dashboard and portable ToolTrial.html. See the [full-stack checks](../docs/tt-002f-verification.md) and [recorded GPT-OSS verification](../docs/tt-003d-verification.md).

Overview opens with the adjustable classifier at 0.45 and recorded GPT-OSS 120B on Standard. Choose either model in either selector or use Swap. Quick guide opens both the GPT-OSS and Qwen examples. Select Challenge and search Evaluations for `negation-05` to see the missed address lookup.

Overview and Experiments show the selected suite's recorded client latency and tokens whenever GPT-OSS is on either side. Comparison JSON includes the same statistics, capture date and evidence fingerprint in `recordedGPT`. Other configurations have no equivalent telemetry here. See the [measurement definitions](../docs/hosted-benchmark.md).

## Local development

The package accepts Node 20.19+ within version 20 or Node 22.12 and later. Windows verification used Node 24.22.3 and npm 10.8.1. Check `node -v` and `npm.cmd -v`. If the default version is too old, run `Get-Command node,npm.cmd -All`. Prepend the compatible runtime and npm launcher directories to PATH in this PowerShell session only. For example, with an existing Node 24 on PATH and a separate user npm launcher, run the following from the project root.

```powershell
$node24 = Get-Command node -All | Where-Object { (& $_.Source -v) -like 'v24.*' } | Select-Object -First 1
if (!$node24) { throw 'Select a compatible Node installation' }
$env:Path = "$(Split-Path $node24.Source);$env:APPDATA\npm;$env:Path"
node -v
npm.cmd -v
Set-Location frontend
```

Install once with `npm.cmd ci` or repeat it after lockfile changes. The remaining commands run from frontend.

```powershell
npm.cmd ci
npm.cmd test
npm.cmd run build
..\.venv\Scripts\python.exe verify-parity.py
npm.cmd run dev
```

Visit the loopback address printed by Vite, normally http://127.0.0.1:5173. The verified API can continue running on port 8011. Stop Vite with Ctrl+C. The dev server and production build need no API key, backend, Docker or LLM. Installation needs network access. To test the production build, use npm.cmd run preview after building. Use the existing portable HTML if you want a single file that opens offline.

## How data gets into the app

prepare-data.mjs reads the JSON object embedded in the verified portable export without executing the HTML. It checks the tool catalog, both labeled suites, replay fingerprints and 208 recorded Qwen decisions against the original files. It validates the GPT-OSS manifest, sample hashes, ordered IDs, tool names and measurements for another 104 decisions. It also reads training prompts for the dataset view. It writes only the ignored src/snapshot.json. A mismatch stops the build. To change the benchmark, regenerate the portable export through the existing Python project and review the evidence separately. Never edit the generated snapshot to fix failed tests.

src/engine.ts performs TF-IDF similarity, logistic classification and case-level regression analysis in the browser. Run verify-parity.py with the project's Python environment to compare both suites across 79 thresholds against the Python engine and verify 312 recorded decisions by ID. parity.mjs transpiles the TypeScript classifier in memory for this check.

## Session modes

Every page reload starts in **Browser mode**. Classification, catalog search and recorded Qwen and GPT-OSS replay use the generated snapshot. Browser saves remain in localStorage under the original key, scoped to the origin and dataset digest. The single-file ToolTrial.html works without Vite.

For **Connected mode**, start FastAPI from the repository root in another PowerShell terminal. Use a project-only database. The default is local-runs.sqlite3.

```powershell
$env:TOOLTRIAL_DATABASE_URL = $null
$env:TOOLTRIAL_HISTORY = 'local-runs.sqlite3'
$env:TOOLTRIAL_SPANS = 'local-spans.jsonl'
.\.venv\Scripts\python.exe -m uvicorn tooltrial.service:app --host 127.0.0.1 --port 8011
```

Select **Local session → Connected mode** in the sidebar. React checks compatibility before sending requests. FastAPI computes both selected reports and the chart summaries. Interactive Playground text goes to Python after a short pause and stays out of comparison history and local spans. Use synthetic input. JSON exports can contain the entered text. No tools execute, and both LLMs always replay saved outputs. The browser checks GPT-OSS decisions against its snapshot and computes performance from the corresponding recording. Older server comparisons retain both stored reports and get a sixth chart bar on read.

Use **Experiments → Save comparison** or **Run evaluation → Run & save** to persist both runs together. Server history lists the latest 100 comparisons. Open an entry to restore its saved reports. Browser saves are never uploaded. After an outage, retry the connection or explicitly use browser mode. For an unconfirmed save, retry the original save with the same ID. Check history before dismissing a retry. A dismissal only clears the local retry key.

## API routing

Vite proxies relative `/api` requests to `http://127.0.0.1:8011`, stripping the prefix. To use another trusted loopback port, set `$env:TOOLTRIAL_API_TARGET = 'http://127.0.0.1:8012'` in the Vite terminal before startup. Do not put secrets in the URL. In the [Docker build](../README.md#run-the-production-build-with-docker-compose), FastAPI serves the compiled `dist/` at [`/app/`](http://127.0.0.1:8012/app/). FastAPI exposes the comparison, capabilities and prediction handlers under `/api` on the same origin while preserving their original paths. The build uses relative asset URLs. Use the trailing slash when linking to the dashboard. A standalone Vite preview serves the build without these FastAPI handlers. No wildcard CORS rule is needed. Keep this unauthenticated development setup on loopback.

Stop each foreground process with Ctrl+C. Restart with the Uvicorn command above and `npm.cmd run dev` in the frontend shell.
