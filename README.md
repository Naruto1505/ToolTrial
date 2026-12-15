# ToolTrial

**Does a support request need a lookup, a change, or no tool at all?** ToolTrial tests that decision before a proposed tool ever runs.

> Has the money made it back to my card yet?

This request asks about an existing refund. Both the catalog search and the trained classifier at a low threshold propose `issue_refund`. Raising the write threshold blocks that proposal. The grader still marks the case as a miss because the user needed `check_refund`.

[Watch the 48-second demo](docs/ToolTrial-demo.mp4) · [Review the experiment](docs/experiment.md)

## React dashboard

For a clean machine, follow the [Docker Compose instructions](#run-the-production-build-with-docker-compose) to run the built dashboard and PostgreSQL together.

The default comparison replays **GPT-OSS 120B** against the 0.45 classifier. On Standard, correct decisions rose from 50/72 to 72/72 with zero incorrect writes for both. On Challenge, GPT-OSS scored 31/32. Open Evaluations and search for `negation-05` to inspect the one incorrect read. Quick guide also opens the Qwen comparison with five regressions.

See the [hosted benchmark](docs/hosted-benchmark.md) for all six configurations, measured request latency, token use and the retrospective routing simulation. The [Windows replay checks](docs/tt-003d-verification.md) cover both session modes. The dashboard uses reviewed recordings only. No API key or model download is required.

Open [the React workspace](frontend/README.md) for setup and [the full-stack verification report](docs/tt-002f-verification.md) for test results. Start Vite with `npm.cmd run dev` from `frontend` using a compatible Node version. Browser mode evaluates the embedded benchmark and keeps comparison settings in this browser. For connected operation, start FastAPI on loopback port 8011 and select **Local session → Connected mode** at the bottom of the sidebar. On mobile, open the sidebar first.

Connected mode sends Playground input to FastAPI. Only explicit benchmark saves create history records. Each comparison links two stored runs and can be restored after a restart. The original dashboard and portable HTML remain available. The original HTML includes Qwen. The React dashboard adds GPT-OSS.

## Paired contrast testing

Would the router open a ticket when asked to count the words in “Open a support ticket”? [Contrast v1](docs/tt-004-contrast.md) changes the intent across 16 pairs of synthetic requests. A pair passes only when both decisions are correct. That exposes a router that repeats a proposal even when the requested action changes.

The 0.45 classifier got 18/32 requests and 4/16 pairs right. It made eight incorrect write proposals. If only its seven abstentions went to a perfect second model, the **mathematical ceiling** would be 22/32 correct. All eight incorrect writes would remain. No second model ran on these cases.

Run the CLI offline from the project root. Add `--json` for individual decisions and group results.

```powershell
.\.venv\Scripts\python.exe -m tooltrial.contrast
```

These targeted examples describe specific failure modes and cannot estimate production error rates. They stay separate from the dashboard and the 104 cases with recorded Qwen and GPT-OSS results. See the [Windows verification](docs/tt-004a-verification.md).

## New in v2

Open **ToolTrial.html** directly for a zero-install demo. Choose **Qwen · zero examples**, then **Qwen · 11 examples**. Switch from Standard to Challenge to see how the result changes on typos, corrections, negations and unsupported requests. The browser replays actual CPU model outputs. New text in the request box runs browser-side search and classification only.

The Qwen2.5-0.5B-Instruct experiment measured 208 decisions across 104 synthetic cases. On the standard suite, adding eleven examples improved the score from 20/72 to 39/72. It also introduced four new incorrect write proposals. On the challenge suite, the stricter classifier proposed a write for a translation request. These are reasons to inspect individual cases before releasing a change.

- [Experiment and reproduction guide](docs/experiment.md) covers both suites, model hashes and limitations.
- [Verification record](docs/verification.md) separates the cloud Linux experiment from the [Windows reproduction](docs/windows-check.md) and lists outstanding checks.
- [Interview guide](docs/interview.md) explains the tradeoffs and suggests a personal extension.
- [Codex handoff](AGENTS.md) contains the first Windows task. Open the folder containing this README as your project root.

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

For source tests, use the project environment and run `python -m unittest discover -s tests -v` from the root. Follow the [frontend guide](frontend/README.md) for the Node tests and parity checks. See [TT-005A verification](docs/tt-005a-verification.md) for isolated browser tests and CI coverage.

## Score the challenge and compare both Qwen runs

```sh
python -m tooltrial --suite challenge eval
python -m tooltrial --suite challenge score evidence/qwen-few-challenge.jsonl
python -m tooltrial score evidence/qwen-standard.jsonl --out local-before.json
python -m tooltrial score evidence/qwen-few-standard.jsonl --against local-before.json
```

The final command intentionally exits 1 because five cases regressed, despite the overall improvement. The wrong-write count and individual regressions measure different things. These commands replay saved decisions without loading model weights.

## Try the classifier in a minute

Open **ToolTrial.html** in a desktop browser. The trained weights are embedded and the demo works offline. Move the write threshold from 0.45 to 0.22, filter for **Wrong writes** and select a request. Move it back to 0.45 and inspect **Correct calls lost**. Type a fresh prompt to compare predictions. Export JSON saves the entire current classifier run.

## What the experiment measured

| Router | Correct / 72 | Accuracy | Wrong writes | Abstentions |
| --- | ---: | ---: | ---: | ---: |
| TF-IDF catalog search | 38 | 52.8% | 15 | 18 |
| Logistic regression, write threshold 0.22 | 61 | 84.7% | 5 | 15 |
| Logistic regression, write threshold 0.45 | 50 | 69.4% | 0 | 32 |

The higher threshold blocked 17 proposals. Twelve were correct write calls. Of the five incorrect ones, one became a correct abstention and four became missed lookups. This explains the net loss of 11 correct decisions. Inspect the per-case results before choosing a policy.

This is a synthetic, English, single-turn benchmark. The 120 training prompts and 72 evaluation prompts were authored for this project. Each of ten tools has ten training prompts and six evaluation prompts. The remaining 20 training and 12 evaluation prompts expect no tool. Some examples use similar phrasing. The comparison measures these examples only. Prompt similarity, small sample size and repeated inspection of this set limit generalization. The table above covers the original baselines. See the experiment guide for the additional language model results.

## Run locally

The Windows checks used Python 3.11.4 and SQLite. The cloud Linux checks used Python 3.12.16 and included PostgreSQL. Both support CPU-only replay without model downloads. From the project directory in PowerShell, run the following commands.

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

The gate fails on any previously correct case that breaks, new wrong write, unknown tool, or violated count limit. Input and transport errors return 2. The reference contains the full 0.45 run. Its SHA-256 fingerprint covers the catalog, training data and evaluation cases. Review changes to the reference like test changes. The GitHub Actions workflow defines backend, frontend and Docker checks and restricts artifacts to the synthetic report and portable HTML. Hosted CI success remains unverified.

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

See [the demo and interview guide](docs/interview.md) for a short walkthrough and [verification notes](docs/verification.md) for the tested scope.
