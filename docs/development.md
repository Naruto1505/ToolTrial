# ToolTrial setup and reproduction

Run from the repository root unless stated otherwise. Recorded replay needs no provider key or model download. Installation and initial builds contact package registries.

## Quick start on Windows

Use normal CPU development mode. No Ollama, Docker or model download is needed. From a PowerShell terminal in the project folder, run the following command.

```powershell
.\Start-ToolTrial.ps1
```

The script creates a local virtual environment if needed, installs dependencies, runs tests and starts FastAPI. Open [the local dashboard](http://127.0.0.1:8011). If PowerShell blocks scripts, use the direct commands under Run locally below. Keep any existing PowerShell policy intact. The PostgreSQL test skips without a dedicated disposable test database.


## Compare saved runs

In the local server dashboard, choose the standard suite and save one run for each Qwen variant, starting with zero examples. Expand **Run history** and click **Compare runs**. Each save rescores recorded tool selections. The API stores the graded results with a dataset fingerprint, router, threshold, timestamp and trace ID. Runs from different suites cannot be compared. SQLite is the default. The standalone HTML uses JSON export instead of a database.

| Endpoint | Purpose |
| --- | --- |
| POST /runs | Save a run with suite standard or challenge and router ml, search, qwen, qwen-few or gpt-oss-120b. Optional threshold affects ml only |
| GET /runs | List recent results and the storage backend |
| GET /runs/{run_id} | Inspect per-case results |
| GET /runs/compare?before=ID&after=ID | Show changes, fixes and new incorrect writes |

Run history records both classifier configurations under ml with the chosen threshold. Use the CLI or POST /score for external trace imports. Set TOOLTRIAL_HISTORY for a custom SQLite path or TOOLTRIAL_DATABASE_URL for an isolated PostgreSQL database. Set TOOLTRIAL_SPANS to a writable JSONL file before starting the server to capture OpenTelemetry spans for scoring and persistence. The Windows starter enables local-spans.jsonl. No remote collector is necessary.


## Run the production build with Docker Compose

Use Docker Desktop in Linux container mode or a Linux Docker engine with Compose v2 or newer. The first build needs access to Docker Hub, npm and PyPI. Docker builds React with Node 24 and runs FastAPI with Python 3.12. No host Node, Python, Vite server, model download or provider key is needed.

From a fresh checkout in PowerShell, create a project-only database password once. Keep the ignored `.env` with the database. Use a new alphanumeric value for `TOOLTRIAL_DB_PASSWORD` and keep it out of shell history and Git. The following commands generate it without displaying it.

```powershell
if (!(Test-Path .env)) {
    "TOOLTRIAL_DB_PASSWORD=$([guid]::NewGuid().ToString('N'))" | Set-Content -Encoding ascii .env
}
docker compose config --quiet
docker compose up --build -d --wait --wait-timeout 180
docker compose ps
```

| Local address | Purpose |
| --- | --- |
| [React dashboard](http://127.0.0.1:8012/app/) | Browser mode works from the bundled snapshot. Select **Local session → Connected mode** to use Python and save comparisons to PostgreSQL. |
| [Original dashboard](http://127.0.0.1:8012/) | Original FastAPI dashboard and run history |
| [Portable HTML](http://127.0.0.1:8012/ToolTrial.html) | Standalone offline demonstration |
| [Swagger](http://127.0.0.1:8012/docs) | Interactive API documentation |

Compose binds only to loopback. If 8012 is busy, set `$env:TOOLTRIAL_PORT = '8013'` before startup or put `TOOLTRIAL_PORT=8013` in `.env` and adjust the URLs. Use `docker compose port app 8000` to see the binding. Leave the native development ports 5173 and 8011 alone.

The database service is private to the Compose network. Compose constructs the app connection from the project password and stores history and local spans in separate named volumes. Native FastAPI defaults to SQLite. Avoid inherited database URL settings during native tests. The optional PostgreSQL checks require a dedicated, disposable `TOOLTRIAL_TEST_DATABASE_URL` and write test records.

```powershell
docker compose exec app python -m tooltrial eval --against data/reference.json
docker compose exec app python -m tooltrial.hybrid
docker compose exec app python -m tooltrial.contrast
Get-Content -Raw tests/check_packaged.py | docker compose exec -T app python -
docker compose logs --tail 60 app db
docker compose restart app
docker compose stop
docker compose up -d --wait --wait-timeout 180
docker compose down
```

`down` removes containers and preserves named volumes. Reuse the same project name and password on the next startup. Adding `--volumes` deletes history and telemetry. Replacing the password file alone will not change an initialized PostgreSQL role. Use `config --quiet` to avoid printing the resolved password.

For source tests, use the project environment and run `python -m unittest discover -s tests -v` from the root. Follow the [frontend guide](../frontend/README.md) for the Node tests and parity checks. See [TT-005A verification](tt-005a-verification.md) for isolated browser tests and CI coverage.


## Score the challenge and compare both Qwen runs

```sh
python -m tooltrial --suite challenge eval
python -m tooltrial --suite challenge score evidence/qwen-few-challenge.jsonl
python -m tooltrial score evidence/qwen-standard.jsonl --out local-before.json
python -m tooltrial score evidence/qwen-few-standard.jsonl --against local-before.json
```

The final command intentionally exits 1 because five cases regressed, despite the overall improvement. The wrong-write count and individual regressions measure different things. These commands replay saved decisions without loading model weights.


## Run locally

The Windows checks used Python 3.11.4 with SQLite and isolated PostgreSQL. The cloud Linux checks used Python 3.12.16 and included PostgreSQL. Both support CPU-only replay without model downloads. From the project directory in PowerShell, run the following commands.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m uvicorn tooltrial.service:app --host 127.0.0.1 --port 8011
```

Open [the dashboard](http://127.0.0.1:8011) or [the interactive API](http://127.0.0.1:8011/docs). Stop with Ctrl+C. For Python 3.12 use `py -3.12`. If the launcher cannot find an installed interpreter, check `python -V` and use `python -m venv .venv` as in the Windows reproduction. The bundled HTML needs no Python.

On macOS or Linux, run `python3.12 -m venv .venv`, then `source .venv/bin/activate` and `python -m pip install -r requirements.txt`. All short python commands in this guide assume the environment's Python. On Windows, substitute `.\.venv\Scripts\python.exe` for `python`.


## Reproduce the results and trigger a failure

```sh
python -m tooltrial eval --router search
python -m tooltrial eval --threshold 0.22
python -m tooltrial eval --threshold 0.45 --against data/reference.json --max-wrong-writes 0 --min-correct 50 --out run.json
python -m tooltrial score examples/regression.jsonl --against data/reference.json
```

The final command deliberately fails with exit code 1 and prints `tc013`. The synthetic trace changes a single abstention to an incorrect refund. Overall accuracy stays the same. A test on accuracy alone misses this regression.

The gate fails on any previously correct case that breaks, new wrong write, unknown tool, or violated count limit. Input and transport errors return 2. The reference contains the full 0.45 run. Its SHA-256 fingerprint covers the catalog, training data and evaluation cases. Review changes to the reference like test changes. The GitHub Actions workflow defines backend, frontend and Docker checks and restricts artifacts to the synthetic report and portable HTML. All three jobs passed on `a1a6c34` in [hosted run 49720663173](https://github.com/Naruto1505/ToolTrial/actions/runs/49720663173). See the [local verification report](tt-006a-verification.md) for the later presentation changes.


## Evaluate an external agent

1. Supply only the prompts from `data/cases.jsonl` and the tool descriptions in `data/catalog.json` to the agent. Keep labels out of the input. Disable tool execution.
2. Record the proposed tool names for each case. Save one JSON object per line with exactly the fields below. An empty list means abstention. Include all 72 IDs exactly once.
3. Run `python -m tooltrial score local.jsonl --out local.json --max-wrong-writes 0`. Read the per-case output. Use `--against local.json` on a later run against the same dataset.

```jsonl
{"id":"tc001","calls":["track_order"]}
{"id":"tc002","calls":[]}
```

Multiple calls fail exact matching, even if the first is correct. Unknown tools have their own error count because their effects are unknown. The scorer checks tool names only. It does not grade arguments, permissions, actual outcomes or multi-turn completion. A successful benchmark never authorizes a write.

### Optional Ollama adapter

When a compatible local model and Ollama server are already installed, replace MODEL_TAG with a tool-capable model's local name.

```sh
python -m tooltrial record MODEL_TAG local.jsonl
python -m tooltrial score local.jsonl --out local.json
```

This submits 72 sequential requests to the Ollama chat endpoint at 127.0.0.1 port 11434. Use a local model for local processing. Each request uses an empty argument schema and captures proposed tool names without calling functions. Choose a model that fits available RAM. This path can be resource intensive. Only the HTTP contract was tested with a mock. No live Ollama model was benchmarked.


## Interfaces

| Interface | Purpose |
| --- | --- |
| POST /predict | Send a JSON object with prompt and optional threshold for both routers' scores and proposals |
| GET /evaluate?threshold=0.45 | Score the entire suite. Use `router=gpt-oss-120b` for offline replay |
| POST /score | Submit a JSON array of decisions for exact grading |
| MCP over stdio | Launch `python -m tooltrial.service` from this directory with a client that uses the virtual environment |

The Model Context Protocol server exposes `benchmark`, `inspect_case` and `preview_route`. Try calling benchmark with threshold 0.22, then inspect_case with case_id tc013. For clients that launch outside the project folder, use the absolute virtual environment Python executable and set the working directory to the extracted folder. These are read-only evaluation interfaces. Keep HTTP on loopback because it has no authentication.


## Implementation

- `tooltrial/core.py` validates data, fits TF-IDF on the catalog and training prompts, and trains multiclass logistic regression on the labeled prompts plus one description per tool. Both methods use word unigrams, bigrams and character trigrams. Search picks the highest cosine similarity at or above 0.12. The classifier selects its top class, abstaining for the none class or when its score is below the applicable threshold. Read actions always use 0.22. These scores are uncalibrated.
- `tooltrial/service.py` serves FastAPI and MCP. `tooltrial/__main__.py` handles CI, trace import, recording and export.
- `tooltrial/dashboard.html` contains the browser implementation. Rebuild the portable demo with `python -m tooltrial html ToolTrial.html` after editing the template, data or model. It embeds vocabulary, model weights and cases. Use public or synthetic inputs for shared exports.
- To adapt the CLI, copy the data directory, edit the catalog, train and cases files, then use `python -m tooltrial --data mydata eval --out mydata/reference.json`. Review the new reference independently. The built-in browser examples assume the supplied support catalog. HTTP and MCP use the bundled data. GET /evaluate and POST /score accept the optional query parameter suite=challenge.
- Optional browser checks require `python -m pip install playwright` and `python -m playwright install chromium`. Run `python -m tests.check_browser` to check the interface and compare all 79 slider settings to Python.

See [the visual walkthrough](interview.md) for a short walkthrough and [verification notes](verification.md) for the tested scope.

## React development

Use Node 24 (verified), or the engine range in [package.json](../frontend/package.json). From `frontend`, run `npm.cmd ci`, `npm.cmd test`, `npm.cmd run build`, then `npm.cmd run dev`. Use `npm` instead of `npm.cmd` on Linux/macOS. Vite normally serves <http://127.0.0.1:5173> and proxies `/api` to port 8011. See the [frontend guide](../frontend/README.md) for modes, parity and API routing.

## Linux Docker startup

From a fresh checkout in a POSIX shell with OpenSSL and Compose installed:

```sh
if [ ! -e .env ]; then
  (umask 077; printf 'TOOLTRIAL_DB_PASSWORD=%s\n' "$(openssl rand -hex 24)" > .env)
fi
docker compose config --quiet
docker compose up --build -d --wait --wait-timeout 180
```

The application is at <http://127.0.0.1:8012/app/>. Linux Compose execution is verified by hosted CI; macOS commands are equivalents, not a native macOS verification claim. Keep `.env` with the volumes and never commit it.

## Optional hosted inference

`python -m tooltrial.hosted smoke` is an offline three-case preview. The hosted CLI makes provider requests when you explicitly supply `--live` for the selected suite. For example, `python -m tooltrial.hosted smoke --live` sends up to three requests. Enter a dedicated Groq key at its hidden terminal prompt, never in an argument, file or screenshot. Requests can consume quota or incur provider charges. See the [hosted CLI protocol](tt-003a-hosted.md) for limits, full-suite previews, checkpoint recovery and local replay. The dashboard has no live inference route.

## Development checks

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m tests.check_packaged
.\.venv\Scripts\python.exe -m tooltrial.hybrid
.\.venv\Scripts\python.exe -m tooltrial.contrast
.\.venv\Scripts\python.exe -m tests.check_browser
Set-Location frontend
npm.cmd test
npm.cmd run build
..\.venv\Scripts\python.exe verify-parity.py
```

Browser checks require Playwright and Chromium, or installed Chrome selected by `CHROME_PATH`. Never point `TOOLTRIAL_TEST_DATABASE_URL` at real history: the tests write records. Without a disposable PostgreSQL URL those tests skip. See the [isolated Compose procedure](tt-005a-verification.md#reproducing-the-isolated-checks) for full database, browser, telemetry and restart checks.
