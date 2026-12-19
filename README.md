# ToolTrial

**Evaluation and regression testing for AI tool selection.** Compare routing strategies, inspect incorrect state-changing proposals, and reproduce recorded model evaluations—without executing a tool.

[![ToolTrial checks](https://github.com/Naruto1505/ToolTrial/actions/workflows/check.yml/badge.svg?branch=main)](https://github.com/Naruto1505/ToolTrial/actions/workflows/check.yml)

![ToolTrial React dashboard comparing classifier 0.45 with recorded GPT-OSS on 72 Standard cases](docs/images/overview.png)

[72-second walkthrough](docs/ToolTrial-react-demo.webm) · [Visual guide](docs/interview.md) · [Setup and reproduction](docs/development.md) · [Architecture](docs/architecture.md)

## The problem

> “Has the money made it back to my card yet?”

The expected proposal is `check_refund`: look up an existing refund. `issue_refund` would propose a new state change. Both are plausible keyword matches, but they mean different things. ToolTrial grades the proposed names and exposes these differences before any action runs. It never issues refunds or executes support tools.

## What the experiments found

- **A better average can hide new failures.** Eleven-shot Qwen gained 19 correct Standard decisions over zero-shot, while introducing five regressions, including four new incorrect write proposals.
- **A stricter write threshold has a cost.** Classifier 0.45 removed all five incorrect Standard writes seen at 0.22, but lost twelve correct write calls.
- **Recorded GPT-OSS scored 103/104 (99.04%)**, with zero incorrect writes, on the original synthetic benchmark. Its one error was a destination lookup.
- **Abstention-only fallback cannot fix accepted mistakes.** The retrospective hybrid simulation reduced hypothetical requests but lost seven correct decisions relative to hosted-only replay.

These are results on small synthetic datasets, not estimates of customer-traffic accuracy or production safety.

## Quick start

**No installation:** download/open [ToolTrial.html](ToolTrial.html) in a browser. This earlier portable interface includes search, classification and recorded Qwen decisions. The current React dashboard also includes GPT-OSS and connected comparison history. Neither demonstration requires a Groq key.

### Run the production build with Docker Compose

Use Docker Desktop with Linux containers, or Linux Docker with Compose v2+. From the project root in PowerShell:

```powershell
if (!(Test-Path .env)) {
    "TOOLTRIAL_DB_PASSWORD=$([guid]::NewGuid().ToString('N'))" | Set-Content -Encoding ascii .env
}
docker compose config --quiet
docker compose up --build -d --wait --wait-timeout 180
```

Open **[the React dashboard](http://127.0.0.1:8012/app/)**. Browser mode evaluates locally; select **Local session → Connected mode** to use FastAPI and PostgreSQL. The build uses Node 24 and Python 3.12; no host runtime or model weights are needed. The first build contacts Docker Hub, npm and PyPI.

`docker compose stop` stops the stack; `docker compose up -d --wait` restarts it. `docker compose down` preserves named volumes. **Adding `--volumes` deletes saved history and traces.** Keep the ignored password file with the database.

[Full setup guide](docs/development.md) includes Windows and Linux commands, port conflicts, Python/React development, safe restart and optional hosted CLI use.

## How it works

ToolTrial scores one expected tool name—or abstention—per request. It compares complete configurations under the same grader: TF-IDF catalog search, two write thresholds for a logistic regression classifier, and recorded LLM decisions. Case-level checks identify lost correct decisions and newly incorrect writes. Unknown tools and multiple proposals fail exact matching.

## Benchmark methodology and results

The original benchmark has **72 Standard + 32 Challenge = 104 cases**, with ten synthetic support tools. Training uses 120 separate authored prompts. Challenge covers negation, correction, typos and unsupported requests.

| Configuration | Standard correct | Incorrect writes | Challenge correct | Incorrect writes |
| --- | ---: | ---: | ---: | ---: |
| Catalog search | 38/72 (52.78%) | 15 | 9/32 (28.13%) | 17 |
| Classifier 0.22 | 61/72 (84.72%) | 5 | 15/32 (46.88%) | 7 |
| Classifier 0.45 | 50/72 (69.44%) | 0 | 14/32 (43.75%) | 1 |
| Qwen zero-shot | 20/72 (27.78%) | 33 | 7/32 (21.88%) | 18 |
| Qwen eleven-shot | 39/72 (54.17%) | 13 | 13/32 (40.63%) | 14 |
| GPT-OSS 120B recorded | 72/72 (100%) | 0 | 31/32 (96.88%) | 0 |

Qwen2.5-0.5B-Instruct used quantized CPU inference with **grammar-constrained label generation**. GPT-OSS used Groq's **native function calling** with empty argument schemas. Models, prompts, quantization and output mechanisms differ; this comparison cannot isolate model size as the cause of a difference. All current dashboard LLM results are offline replays, not fresh inference.

![The one recorded GPT-OSS Challenge error: destination lookup versus shipment tracking](docs/images/negation-05.png)

In `negation-05`, “where my order is going” was labeled `get_address`, while the recording proposed `track_order`. The phrasing admits ambiguity; the original label and recording remain unchanged. See [methods, latency and provenance](docs/hosted-benchmark.md).

## Regression detection

With the Python environment installed:

```sh
python -m tooltrial eval --against data/reference.json
python -m tooltrial score examples/regression.jsonl --against data/reference.json
```

The first gate passes. The second deliberately exits **1**, identifying `tc013`: a missed lookup becomes an incorrect refund proposal while accuracy stays **50/72**. Input/setup errors return 2. Accuracy alone would miss this behavioral regression.

![Qwen comparison showing five regressions despite a net gain of 19 correct Standard decisions](docs/images/qwen-regressions.png)

Increasing the classifier write cutoff from 0.22 to 0.45 blocks 17 Standard proposals: twelve correct writes and five incorrect writes. One blocked error becomes a correct abstention; four remain missed lookups. Net accuracy falls by eleven cases. Read thresholds stay at 0.22; scores are uncalibrated.

## Hybrid routing experiment

The **retrospective simulation** keeps every nonempty classifier 0.45 proposal and substitutes the recorded GPT-OSS decision only on abstention. It scores **96/104 (92.31%)**, with **one incorrect write** and **50 hypothetical hosted requests**, a **51.92% request reduction**. It loses seven correct decisions relative to GPT-OSS alone. Request/token savings are simulated; no production cost savings were measured. [Policy and case-level losses](docs/hosted-benchmark.md#retrospective-offline-simulation).

## Independent contrast evaluation

The separate **32-case, 16-pair** stress test changes intent across quotation, negation, correction and destination requests. Classifier 0.45 scores **18/32 (56.25%)**, but only **4/16 pairs (25%)** are fully correct, with eight incorrect writes. Pair grading reveals when the same proposal persists despite an intent change.

Under fixed abstention-only fallback, even a hypothetical perfect second model could reach at most **22/32 (68.75%)**: ten accepted wrong proposals never reach it. This is a mathematical bound, not a model result. Only local search and classifier configurations were evaluated on Contrast; no Qwen/GPT-OSS Contrast recordings exist. [Frozen dataset, labels and reproduction](docs/tt-004-contrast.md).

## Architecture

```mermaid
flowchart LR
  Snapshot[Verified benchmark snapshot] --> React[React dashboard]
  React --> Browser[Browser search, classification and replay]
  React -->|Connected mode, same-origin API| API[FastAPI]
  API --> Engine[Python evaluation engine]
  Evidence[Reviewed recorded decisions] --> Engine
  API --> Store[SQLite or PostgreSQL]
  API --> Trace[Local OpenTelemetry spans]
```

The [architecture guide](docs/architecture.md) covers snapshot validation, storage, MCP, the isolated hosted CLI and regression CI. No dashboard path calls a hosted model. Docker serves the compiled React app and FastAPI together on loopback.

## Development and reproducibility

[Development commands](docs/development.md#development-checks) cover Python tests, frontend tests/build, portable checks and prediction parity. Data fingerprints and capture hashes protect the recorded evidence; replay reproduces grading, not a future provider response. Keep new experiments separate from original captures.

Windows and cloud Linux checks have passed. Actual [hosted CI run 49720663173](https://github.com/Naruto1505/ToolTrial/actions/runs/49720663173) passed backend, frontend and Docker jobs on `a1a6c34`, including 56 Python tests without skips and 21 frontend tests. See the [current local preparation report](docs/tt-006a-verification.md) for the updated branch. The workflow badge tracks `main`; private repository badges and run pages may be unavailable without authorized GitHub access.

## Limitations

- Synthetic English, single-turn cases, limited sample size, related phrasing and repeated inspection limit generalization. Contrast was authored after earlier failures and is a targeted diagnostic, not a random holdout.
- Only proposed names are graded: not arguments, permissions, execution outcomes or multi-turn task completion. A passing benchmark never authorizes an action.
- Client latency includes network time and excludes deliberate request pauses. No production load, cost or comparable Qwen timing study is claimed.
- HTTP has no authentication and is intended for loopback. Public hosting remains planned. The Ollama adapter has mocked contract coverage, not a live benchmark.

## Supporting documentation and attribution

- [Visual demo and interview guide](docs/interview.md)
- [Architecture](docs/architecture.md) and [setup/reproduction](docs/development.md)
- [Original Qwen experiment](docs/experiment.md), [GPT-OSS benchmark](docs/hosted-benchmark.md), [Contrast](docs/tt-004-contrast.md)
- [Historical cloud verification](docs/verification.md), [Windows baseline](docs/windows-check.md), [Docker verification](docs/tt-005a-verification.md)
- [Model, font and asset attribution; license decision](docs/attribution.md)

No project license has been selected. The repository remains private pending owner review; do not assume an open-source reuse grant. Third-party components retain their own licenses. No model weights are redistributed.
