# TT-002F · React and FastAPI on Windows

14 December 2026 · `feat/react-frontend` · Base `fd60ec0`

## Architecture

[Local setup and restart instructions](../frontend/README.md) cover Node selection and both servers. The Vite development proxy removes `/api` from same-origin requests. For a future static build, route that prefix to FastAPI on the same origin. The application has no authentication and is intended for loopback development.

Each reload starts in browser mode. No health probe or prompt transmission is required to browse the snapshot, score cases, replay Qwen, save browser settings or export JSON. Browser history remains origin-specific. Selecting connected mode checks the API version, routers, both dataset fingerprints and configured storage before enabling Python results. The capabilities check does not exercise database writes.

The typed client checks required fields, matches rows by ID and rejects mismatched digests. Playground changes wait 300 ms before prediction. Requests time out after 15 seconds and obsolete requests are cancelled. The UI checks capabilities every 30 seconds while connected. An error offers explicit reconnection or browser mode. Neither choice uploads prior browser saves. The dataset viewer uses the bundled benchmark in both modes.

| FastAPI route | Purpose |
| --- | --- |
| GET /capabilities | Version 1, suite digests, supported routers and storage type |
| POST /predict | Existing Python prediction interface with prompt and decimal write threshold |
| POST /comparisons/preview | Stateless pair, five chart summaries and case-level changes |
| POST /comparisons | Persist or retrieve a pair using a client-generated 32-character hex ID |
| GET /comparisons | Latest 100 saved pair configurations and identifiers |
| GET /comparisons/{key} | Stored reports, chart summaries and changes from the shared Python comparator |

Both comparison POSTs accept suite, digest, before, after and threshold. Save adds id. UI method few maps to qwen-few. The Python adapter resolves base to ml at 0.22, and ml uses the selected percentage divided by 100. The read cutoff stays at 0.22. Search retains its own similarity threshold. Both Qwen methods replay captures. No tool runs.

SQLite defaults to `local-runs.sqlite3`. An additive tooltrial_comparisons table links two immutable tooltrial_runs records with deferred foreign keys. The pair includes the configuration, dataset digest, creation time, chart summaries and trace ID. The database reserves the ID and inserts both runs in one transaction. The same ID and configuration return the existing pair. Conflicting reuse returns HTTP 409. The UI holds an unresolved retry key in session storage when available and requires an explicit retry. Check history before dismissing it or starting a new save from another tab. No server deletion was added.

## Automated checks

Windows, PowerShell 7.6.9, Python 3.11.4 in the existing virtual environment, Node 24.22.3 selected through session PATH, npm 10.8.1, Vite 7.3.8 and Chrome 158.0.8127.108. The default Node 20.11.1 was below the supported range. No new package dependencies were required.

From frontend, ran `npm.cmd test`, `npm.cmd run build` and `..\.venv\Scripts\python.exe verify-parity.py`. From the repository root, ran the following checks with the virtual environment interpreter.

```sh
python -m unittest discover -s tests -v
python -m tooltrial eval --threshold 0.45 --against data/reference.json --max-wrong-writes 0 --min-correct 50
python -m tooltrial score examples/regression.jsonl --against data/reference.json
python -m tooltrial score evidence/qwen-standard.jsonl --out local-results/tt002f/before.json
python -m tooltrial score evidence/qwen-few-standard.jsonl --against local-results/tt002f/before.json
python -m tooltrial --suite challenge score evidence/qwen-challenge.jsonl
python -m tooltrial --suite challenge score evidence/qwen-few-challenge.jsonl --min-correct 13 --max-wrong-writes 14
python -m tests.check_browser
```

Create the ignored output folder before the CLI exports. The optional browser check used CHROME_PATH with installed Chrome.

| Check | Observed result |
| --- | --- |
| Vitest | 17 passed, including offline behavior, activation, malformed responses, delayed predictions, save retry, history separation and export provenance |
| Build | Strict TypeScript and production bundle passed. Two non-fatal Lucide use-client warnings |
| Python | 27 passed, one PostgreSQL skip. Covered all 40 ordered method pairs across two suites, duplicate concurrent submissions, rollback during second insertion, reopening storage, traces, original HTTP and MCP behavior |
| Parity | All 8,216 TypeScript classifier decisions matched Python across 104 cases and 79 thresholds |
| Standard gate | Exit 0, 50/72 correct, zero wrong writes. Fixture exited 1 for tc013 at unchanged accuracy |
| Replay | Standard comparison exited 1 as expected. Challenge checks exited 0. All 208 decisions preserved |
| Offline UI | Original browser checks passed at 390 and 1250 px with all 5,688 decisions matching Python. Opened ToolTrial.html offline and switched from standard to challenge replay. |
| Integrity | All nine evidence files matched main byte for byte. Data, portable HTML and original dashboard were unchanged |

## Results on synthetic data

Each cell shows correct decisions and incorrect write proposals.

| Method | Standard, 72 cases | Challenge, 32 cases |
| --- | --- | --- |
| Search | 38 / 15 | 9 / 17 |
| Classifier 0.22 | 61 / 5 | 15 / 7 |
| Classifier 0.45 | 50 / 0 | 14 / 1 |
| Qwen zero examples | 20 / 33 | 7 / 18 |
| Qwen eleven examples | 39 / 13 | 13 / 14 |

The standard comparison gained 19 correct decisions from 23 fixes and four lost correct calls. Four new wrong writes overlapped three losses, giving five distinct regressions. The 44 remaining grades include 26 identical predictions and 18 changed predictions. The dashboard computes this breakdown per comparison. A chart-specific class avoids the Tailwind ring shadow while preserving focus outlines.

## Browser and persistence checks

Playwright used Chrome at 1440 × 1000 and 390 × 844 with a dedicated Vite proxy on 5181 and a separate FastAPI process on 8021. The test used an isolated SQLite file and JSONL spans. No test comparisons were written to the normal history.

1. With the isolated API stopped, exercised browser evaluation, export, custom input and browser history with zero API requests.
2. Started FastAPI and selected connected mode. Compared the complete standard and challenge Qwen reports with browser exports. Checked case search, the inspection dialog, the Playground proposal against POST /predict, threshold changes, light and dark themes, navigation, charts and dataset headings.
3. Fired two rapid save clicks. Each viewport produced one POST, one pair and two linked runs. Matched both run IDs and the shared trace ID in SQLite with the export and local spans. The custom request was absent from spans.
4. Refreshed, confirmed browser history remained separate, reconnected and restored the server comparison. Stopped the isolated backend, changed suite and verified a visible error with export disabled. Explicit browser selection restored local operation.
5. Restarted FastAPI on the same isolated database, reconnected and verified identical saved IDs and results. No horizontal document overflow or uncaught page errors occurred.

Local screenshots and test artefacts are ignored under `local-results/tt002f/`. Open local-results/tt002f/index.html locally. The gallery covers overview, case inspection, Playground, datasets, experiments and unavailable-server states for both viewport sizes.

The normal Vite and FastAPI roots subsequently returned HTTP 200 on 5173 and 8011. The normal proxy returned API version 1, SQLite and the four supported routers. The existing Vite process reloaded its configuration. The original ToolTrial Uvicorn worker was restarted to load the new endpoints.

## Limits

The PostgreSQL path uses the existing driver and shared SQL but had no disposable database for this verification. The mobile checks simulated a viewport in Chrome. Other browsers, physical devices and production proxy routing remain unverified. No model download, live inference, Docker, hosted CI, public deployment or publication was performed.
