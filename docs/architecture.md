# ToolTrial architecture

ToolTrial evaluates proposals, never tool execution. There are two web computation
paths and a separate optional inference CLI. The bundled recordings are data, not
running models.

## Application paths

```mermaid
flowchart TB
  HTML["Portable HTML export"] --> Prep["Snapshot validation"]
  Evidence["Recorded decisions"] --> Prep
  Cases["Catalog and cases"] --> Prep
  Prep --> Build["Vite build"]
  Build --> UI["React dashboard"]
  UI --> TS["Browser evaluation"]
  TS --> Local["Browser storage"]
  UI --> API["FastAPI in connected mode"]
  API --> Lab["Python grader"]
  MCP["MCP over stdio"] --> Lab
  API --> DB["SQLite or PostgreSQL"]
  API --> Trace["Local traces"]
```

[`prepare-data.mjs`](../frontend/prepare-data.mjs) reads the portable payload without
executing HTML, checks suite and replay fingerprints, and validates GPT-OSS sample
hashes and measurements. Git ignores the generated snapshot. It contains
the trained classifier coefficients and vocabulary, catalog, cases and recordings.
[`engine.ts`](../frontend/src/engine.ts) computes search, classification, exact grades
and comparison deltas locally. No provider request is necessary.

[`service.py`](../tooltrial/service.py) keeps the original `/` dashboard, `/docs`,
portable `/ToolTrial.html` and production `/app/`. React uses `/api` aliases for
prediction, capabilities and comparisons. Vite development proxies `/api` to the
native backend; Docker uses the same origin. Browser mode is the default after
reload. Connected mode checks suite fingerprints before use; browser history is
not uploaded. Playground inputs go to Python only in connected mode and are not
saved as comparison history.

[`core.py`](../tooltrial/core.py) trains TF-IDF features and multiclass logistic
regression using synthetic training prompts and tool descriptions. Search uses
a cosine similarity cutoff of 0.12. Classifier read proposals use 0.22; writes use the
selected cutoff. These are uncalibrated scores. Both return names, not executable
functions. [`recorded.py`](../tooltrial/recorded.py) validates GPT-OSS evidence;
[`runs.py`](../tooltrial/runs.py) validates and replays the original Qwen captures
through the same grader.

[`history.py`](../tooltrial/history.py) and [`runs.py`](../tooltrial/runs.py) store
graded rows with configuration, dataset digest and trace identifiers. Comparison
saves atomically link two runs; retries with the same request ID are idempotent.
SQLite and PostgreSQL implement the same history interface. Local telemetry records
evaluation metadata and parent/child spans, not Playground text or provider keys.

MCP exposes `preview_route`, `benchmark` and `inspect_case` over stdio. These are
read-only evaluation operations. They do not expose support-tool dispatch.

## Recording versus replay

```mermaid
flowchart TB
  CLI["Explicit live request"] --> Groq["Groq"]
  Groq --> Raw["Private checkpoint"]
  Reviewed["Reviewed recordings"] --> Replay["Offline replay"]
  Raw --> Grade["Exact-name grader"]
  Replay --> Grade
  Labels["Expected labels"] --> Grade
  Grade --> Report["Case results and regressions"]
```

[`hosted.py`](../tooltrial/hosted.py) previews offline by default. The explicit
`--live` operation alone creates a provider client, uses hidden key entry, sends
synthetic benchmark prompts without expected labels, and checkpoints completed
decisions under ignored `local-results/hosted/`. Unexpected responses fail instead
of becoming abstentions. No tool executes. The React app has no live hosted route.
Reviewed captures require an explicit separate provenance/privacy review before
they become distributable evidence; the diagram does not imply automatic promotion.

Qwen's historical CPU recording used constrained label generation. GPT-OSS used
native function calling. Offline replay verifies the stored decisions and scoring;
it cannot authenticate the original remote service or guarantee a future answer.
[`hybrid.py`](../tooltrial/hybrid.py) substitutes recorded GPT-OSS decisions only for
classifier abstentions. [`contrast.py`](../tooltrial/contrast.py) evaluates the
independent paired set with local baselines, without LLM recordings.

## Regression and delivery checks

```mermaid
flowchart TB
  Change["Push or pull request"] --> Backend["Backend tests"]
  Change --> Frontend["Frontend tests and build"]
  Backend --> Gates["Regression gates and replay"]
  Gates --> Portable["Portable checks"]
  Portable --> Docker["Docker Compose checks"]
  Frontend --> Docker
  Docker --> Checks["Browser, storage and tracing"]
  Backend --> Artifact["Synthetic report and HTML"]
```

[`check.yml`](../.github/workflows/check.yml) has read-only repository permissions.
Its backend job rejects skipped PostgreSQL tests. The Docker job waits for backend
and frontend success, uses a unique disposable project and loopback port, checks
saved history across recreation, then removes only its own test resources.
[`Dockerfile`](../Dockerfile) builds React with Node 24 and serves the compiled
bundle with Python 3.12 as a non-root app user. [`compose.yaml`](../compose.yaml)
keeps PostgreSQL unexposed and persists history and spans in named volumes.

The gate catches lost correct decisions, new incorrect writes, unknown names and
violated count limits. It returns 1 for a regression and 2 for input/setup errors.
Tests do not call live providers. Hosted CI is verified on the baseline commit;
the presentation update has separate [local verification](tt-006a-verification.md).
Public hosting, authentication and production operations are not implemented here.
