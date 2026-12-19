# TT-005A · Production packaging and local CI checks

Historical report: the hosted-CI limitation at the end applied to TT-005A.
TT-005B-2 subsequently verified all three jobs on `a1a6c34` in
[run 49720663173](https://github.com/Naruto1505/ToolTrial/actions/runs/49720663173).
See [TT-006A](tt-006a-verification.md) for the current local preparation branch.

15 December 2026 · Windows · `feat/react-frontend` from `9448420`. See [startup and shutdown instructions](../README.md#run-the-production-build-with-docker-compose).

## Environment and design

| Component | Observed |
| --- | --- |
| Docker Desktop | Desktop CLI plugin 4.100.1, client and server 29.9.3, Compose 5.7.1 |
| Engine | Linux amd64, WSL2 kernel 6.18.58.1, 8 CPUs and about 7.6 GiB of engine memory |
| Free space at preflight | About 25.5 GiB on the system drive and 19.4 GiB on the project drive |
| Host | PowerShell 7.6.9, Python 3.11.4 in the project environment, Node 24.22.3 and npm 10.8.1 via session PATH |
| Containers | Python 3.12.16, PostgreSQL 16.16, Node 24 build stage |

The original Dockerfile built successfully. A network-disabled run confirmed it lacked the React bundle, hybrid module and deliberate regression fixture. The revised image builds React with locked `npm ci`, verified snapshot preparation, TypeScript and Vite. The runtime contains the compiled assets, Python app, portable HTML, fixtures, six data files and all twelve reviewed evidence files. It has no Node dependencies, private captures, credentials, host environment, database, traces or development server in its application directory. The build allowlist excludes local outputs. The Python stage installs the pinned direct requirements and checks dependency compatibility.

FastAPI serves React under `/app/` and retains the original `/`, `/docs`, OpenAPI and existing API paths. `/ToolTrial.html` serves the standalone export. The same handlers serve React's same-origin `/api` comparison, capability and prediction requests. No wildcard CORS, live provider route or tool dispatch was added.

## Build and readiness

I exported staged Git trees with `git write-tree` and `git archive`. The clean inputs excluded Git metadata, environments, snapshots, dist, node_modules, captures and databases. An initial Windows export converted some inputs to CRLF. Repository attributes now pin the affected build inputs to LF. After rebuilding, SHA-256 matched for **all 40 application files** between the clean export and the working-copy build. Both packaged data and evidence matched the workspace byte for byte. All original datasets, reference and captures remained unchanged.

The final clean image measured **611,862,083 bytes** (about 584 MiB) via Docker image inspection. The demo measured 611,862,092 bytes. Their packaged files matched. Image layer sizes can vary. Base tags and transitive Python dependency resolution can change over time. This verification covers the tested versions.

The dedicated verification stack used a fresh project name, a temporary ignored password, `TOOLTRIAL_PORT=0` and no inherited application or test database URLs. The first Compose startup, including the PostgreSQL pull, took about 31 seconds after building. PostgreSQL passed its TCP readiness probe before app startup. The app health check requires both a database-backed run listing and the built React page. After each restart I waited for both health states and explicitly read four runs before checking persistence. The dynamic host port changed on restart. The database had no published port. Both native development servers continued to respond.

## Reproducing the isolated checks

Use a **fresh disposable project** from the source root with Docker running. The browser test writes two synthetic comparisons. Use the existing Python environment with Playwright and Chromium installed, or set `CHROME_PATH` to installed Chrome. The following PowerShell commands express the verification sequence with session-only settings. Use a separate terminal from any normal application stack.

```powershell
$env:TOOLTRIAL_DATABASE_URL = $null
$env:TOOLTRIAL_TEST_DATABASE_URL = $null
$env:TOOLTRIAL_SPANS = $null
$env:TOOLTRIAL_DB_PASSWORD = [guid]::NewGuid().ToString('N')
$env:TOOLTRIAL_PORT = '0'
$project = 'tooltrial-check-' + [guid]::NewGuid().ToString('N')
$dc = @('compose','-p',$project,'-f','compose.yaml')
docker @dc config --quiet
docker @dc up --build -d --wait --wait-timeout 180
docker @dc ps
$port = (docker @dc port app 8000).Split(':')[-1]
Get-Content -Raw tests/check_packaged.py | docker @dc exec -T app python -
.\.venv\Scripts\python.exe -m tests.check_production $port
Get-Content -Raw tests/check_stack.py | docker @dc exec -T app python -
docker @dc restart app
docker @dc up --no-build -d --wait --wait-timeout 180
Get-Content -Raw tests/check_stack.py | docker @dc exec -T app python -
docker @dc restart db
docker @dc up --no-build -d --wait --wait-timeout 180
Get-Content -Raw tests/check_stack.py | docker @dc exec -T app python -
docker @dc up --no-build --force-recreate -d --wait --wait-timeout 180
Get-Content -Raw tests/check_stack.py | docker @dc exec -T app python -
$port = (docker @dc port app 8000).Split(':')[-1]
.\.venv\Scripts\python.exe -m tests.check_production $port --restore-only
```

Compare the two IDs and hashes printed at each step. Only after verifying them, remove the disposable stack with `docker @dc down --volumes --rmi local`. This deletes the isolated database. The actual run removed the temporary stack, networks, volumes, test credentials and source exports. A separate clean demo with its own volumes was left on loopback port 8012.

## Observed results

| Check | Result |
| --- | --- |
| PostgreSQL and SQLite | `python -m unittest discover -s tests -v` passed 56/56 twice, on Windows and on Linux Python 3.12 with read-only source. Zero skips. Each used its own disposable PostgreSQL instance, separate from the app. Only the test child received the test database URL. |
| Transactions | A simulated second insert failure raised the expected exception and rolled back the first run and comparison. Concurrent requests for the same key returned an identical pair with only two new runs. Conflicting key reuse and a changed digest returned 409. Invalid thresholds returned 422. SQLite checks passed. |
| Persistence | Desktop saved Standard and mobile saved Challenge, both classifier 0.45 against recorded GPT-OSS. Each rapid double click sent one save request. Direct SQL joins verified two comparisons, four linked runs, matching digests, trace IDs and complete result rows. Retries returned the original identifiers. |
| Restarts | The two complete API result hashes stayed identical after app restart, database restart, forced recreation with retained volumes and the final clean rebuild. Standard SHA-256 began `50b1afe95ce8`, Challenge `b184238e9372`, using sorted-key Python JSON. Browser restoration passed after refresh, restart and recreation. |
| Telemetry | UID 10001 could append to the named trace volume. The last check counted 234 score spans, 32 previews, seven comparisons and seven persistence operations including retries. Each saved trace had a root, six score children and one persistence child. The chart counts, parent IDs, suite, database, run and comparison metadata agreed. |
| Privacy | The exporter used local JSONL only. The observed attribute keys were restricted to experiment metadata. Tests checked for the generated database password, connection string prefix, authorization and API-key markers, synthetic header marker and Playground text. None appeared. |
| Browser | Playwright drove installed Chrome 158.0.8127.108 at 1440 × 1000 and simulated 390 × 844 against the Docker build. Both themes, navigation, both suites, all six methods, charts, recorded telemetry, negation-05, Python Playground, exports and history passed. Aborting a capability request exposed retry and allowed browser-only recovery. |
| Assets and routes | Two local fonts loaded per viewport. No uncaught errors, unexpected external requests, broken assets or horizontal overflow were observed. Root, React, portable HTML, Swagger and OpenAPI returned 200. Unknown React and API paths returned 404. The original offline browser checks matched 5,688 decisions. |
| Frontend | In a clean export, `npm.cmd ci --no-audit --no-fund`, `npm.cmd test`, `npm.cmd run build` and `verify-parity.py` passed. 21 tests, 8,216 classifier decisions and 312 recorded decisions matched. The Vite build included TypeScript compilation. |

Screenshots and diagnostic logs stayed in the ignored local results directory. Tests used synthetic inputs only. The deliberately injected failure produces a 500 in the test log. Existing Starlette, Pydantic settings and Lucide build warnings were nonblocking.

## Packaged evaluation and CI

`python -m tests.check_packaged` ran on Windows. The same script ran through stdin inside the image. Standard passed at 50/72 with zero wrong writes and Challenge reproduced 14/32 with one. The deliberate fixture exited 1 with exactly tc013. Qwen zero-shot and eleven-shot scored 20/72 and 39/72 on Standard, 7/32 and 13/32 on Challenge. GPT-OSS scored 72/72 and 31/32 with zero wrong writes. Hybrid replay returned 96/104 with 50 substitutions and one wrong write. Contrast 0.45 reproduced 18/32, four complete pairs and eight wrong writes. The full frozen digest matched the [contrast report](tt-004-contrast.md). No hosted inference was performed.

The [workflow](../.github/workflows/check.yml) implements read-only backend and frontend jobs followed by a Docker job. It provisions PostgreSQL separately for the backend suite and fails on skips. The Docker job checks live loopback readiness, production browser operation, SQL, telemetry and recreation. Failure diagnostics and cleanup are scoped to that job. Only the synthetic Standard report and portable HTML are eligible for artifact upload.

**Static validation passed** with actionlint 1.7.7 and ShellCheck after correcting an unused loop variable. Compose configuration passed silent validation. Local equivalents ran successfully. **Hosted GitHub Actions remains pending** including runner setup, caches and artifact upload. The loopback demo has no authentication. Public deployment, external load, other browsers and physical devices were outside this verification.
