# ToolTrial

**Test which tool an AI system would call before it takes action.** ToolTrial compares routing strategies, flags risky changes in tool selection and replays recorded model decisions offline.

[![ToolTrial checks](https://github.com/Naruto1505/ToolTrial/actions/workflows/check.yml/badge.svg?branch=main)](https://github.com/Naruto1505/ToolTrial/actions/workflows/check.yml)

[Watch the 50-second demo](docs/ToolTrial-50s.mp4) · [Explore the cases](docs/interview.md) · [Quick start](#quick-start) · [Architecture](docs/architecture.md)

> “Where is the credit for order 903?”

The expected tool is `check_refund`. With zero examples, Qwen proposed `get_address`. With eleven examples it proposed `issue_refund`. Both answers scored zero, but the second proposed a change to the customer's account. ToolTrial caught that regression without executing either tool.

![Qwen Standard comparison showing 23 fixes and five regressions, including four new incorrect write proposals](docs/images/qwen-regressions.png)

## What changed across 72 synthetic requests?

Qwen improved from **20/72 to 39/72**. It fixed 23 cases and lost four previously correct decisions. It also introduced four new incorrect write proposals. Three of those overlapped with the lost correct decisions. The refund question above accounts for the extra case, bringing the total to **five distinct regressions**.

[Inspect the refund case](docs/images/qwen-case.png) · [Reproduce the comparison](docs/development.md#score-the-challenge-and-compare-both-qwen-runs) · [Read the original experiment](docs/experiment.md)

## Quick start

For an offline preview, download [ToolTrial.html](ToolTrial.html) and open the saved file in a browser. This earlier interface includes search, classification and recorded Qwen decisions.

For the current React dashboard, all six configurations and PostgreSQL history, use Docker Compose. Both options work without an API key. [Linux setup](docs/development.md#linux-docker-startup) · [Python and React development](docs/development.md)

### Run the production build with Docker Compose

Use Docker Desktop with Linux containers, or Linux Docker with Compose v2+. Run these commands in PowerShell from the project root.

```powershell
if (!(Test-Path .env)) {
    "TOOLTRIAL_DB_PASSWORD=$([guid]::NewGuid().ToString('N'))" | Set-Content -Encoding ascii .env
}
docker compose config --quiet
docker compose up --build -d --wait --wait-timeout 180
```

Open **[the React dashboard](http://127.0.0.1:8012/app/)**. Browser mode evaluates locally. Select **Local session → Connected mode** to use FastAPI and PostgreSQL. The build uses Node 24 and Python 3.12 inside Docker. The recorded models require no weight downloads. The first build contacts Docker Hub, npm and PyPI.

`docker compose stop` stops the stack. Use `docker compose up -d --wait` to restart it. `docker compose down` preserves named volumes. **Adding `--volumes` deletes saved history and traces.** Keep the ignored password file with the database.

[Full setup guide](docs/development.md) includes Windows and Linux commands, port conflicts, Python/React development, safe restart and optional hosted CLI use.

## How it works

Each request expects one tool name or an abstention. The same grader scores TF-IDF catalog search, logistic regression at two write thresholds and recorded LLM decisions. Case-level checks identify lost correct decisions and newly incorrect writes. Unknown tools and multiple proposals fail exact matching.

## Benchmark methodology and results

![React dashboard showing six configurations on Standard](docs/images/overview.png)

The original benchmark has **72 Standard + 32 Challenge = 104 cases**, with ten synthetic support tools. Training uses 120 separate authored prompts. Challenge covers negation, correction, typos and unsupported requests.

| Configuration | Standard correct | Incorrect writes | Challenge correct | Incorrect writes |
| --- | ---: | ---: | ---: | ---: |
| Catalog search | 38/72 (52.78%) | 15 | 9/32 (28.13%) | 17 |
| Classifier 0.22 | 61/72 (84.72%) | 5 | 15/32 (46.88%) | 7 |
| Classifier 0.45 | 50/72 (69.44%) | 0 | 14/32 (43.75%) | 1 |
| Qwen zero-shot | 20/72 (27.78%) | 33 | 7/32 (21.88%) | 18 |
| Qwen eleven-shot | 39/72 (54.17%) | 13 | 13/32 (40.63%) | 14 |
| GPT-OSS 120B recorded | 72/72 (100%) | 0 | 31/32 (96.88%) | 0 |

**Recorded GPT-OSS selected the expected tool or correctly abstained in 103 of 104 cases (99.04%)**, with zero incorrect write proposals. The score describes one recorded decision per synthetic request.

Qwen2.5-0.5B-Instruct used quantized CPU inference with **grammar-constrained label generation**. GPT-OSS used Groq's **native function calling** with empty argument schemas. Models, prompts, quantization and output mechanisms differ. The comparison cannot isolate the effect of model size. The dashboard replays stored LLM decisions offline.

![The one recorded GPT-OSS Challenge error: destination lookup versus shipment tracking](docs/images/negation-05.png)

In `negation-05`, “where my order is going” was labeled `get_address`, while the recording proposed `track_order`. The phrasing could suggest tracking or a shipping address. The benchmark preserves the original label and recording. See [methods, latency and provenance](docs/hosted-benchmark.md).

## Regression detection

Run both commands in the project’s Python environment.

```sh
python -m tooltrial eval --against data/reference.json
python -m tooltrial score examples/regression.jsonl --against data/reference.json
```

The first gate passes. The second deliberately exits **1**, identifying `tc013`. A missed lookup becomes an incorrect refund proposal while accuracy stays **50/72**. Input/setup errors return 2. Accuracy alone would miss this behavioral regression.

### What happens when the classifier requires more confidence?

Increasing the classifier write cutoff from 0.22 to 0.45 blocks 17 Standard proposals, including twelve correct writes and five incorrect writes. One blocked error becomes a correct abstention. Four remain missed lookups. The number of correct decisions falls by eleven. Read thresholds stay at 0.22. Scores are uncalibrated.

## Hybrid routing experiment

The **retrospective simulation** keeps every nonempty classifier 0.45 proposal and substitutes the recorded GPT-OSS decision only on abstention. It scores **96/104 (92.31%)**, with **one incorrect write proposal** and **50 hypothetical hosted requests**, a **51.92% request reduction**. It loses seven correct decisions relative to GPT-OSS alone. Request/token savings are simulated. Production costs remain unmeasured. [Policy and case-level losses](docs/hosted-benchmark.md#retrospective-offline-simulation).

## Independent contrast evaluation

The separate **32-case, 16-pair** stress test changes intent across quotation, negation, correction and destination requests. Classifier 0.45 scores **18/32 (56.25%)**, but only **4/16 pairs (25%)** are fully correct, with eight incorrect writes. Pair grading reveals when the same proposal persists despite an intent change.

Under fixed abstention-only fallback, even a hypothetical perfect second model could reach at most **22/32 (68.75%)** because ten accepted wrong proposals never reach it. This ceiling follows from the routing policy. Only local search and classifier configurations were evaluated on Contrast. [Frozen dataset, labels and reproduction](docs/tt-004-contrast.md).

## Architecture

```mermaid
flowchart TB
  Snapshot["Verified snapshot"] --> React["React dashboard"]
  React --> Local["Browser evaluation"]
  React --> API["FastAPI in connected mode"]
  API --> Engine["Python grader"]
  API --> Store["SQLite or PostgreSQL"]
  API --> Trace["Local traces"]
  Evidence["Recordings"] --> Engine
```

The [architecture guide](docs/architecture.md) covers snapshot validation, storage, MCP, the isolated hosted CLI and regression CI. No dashboard path calls a hosted model. Docker serves the compiled React app and FastAPI together on loopback.

## Development and reproducibility

[Development commands](docs/development.md#development-checks) cover Python tests, frontend tests/build, portable checks and prediction parity. Data fingerprints and capture hashes help detect changes to the evidence. Replay reproduces grading. A fresh provider response may differ. Keep new experiments separate from original captures.

The baseline [hosted CI run 49720663173](https://github.com/Naruto1505/ToolTrial/actions/runs/49720663173) passed backend, frontend and Docker jobs on `a1a6c34`, including 56 Python tests without skips and 21 frontend tests. The [subsequent local checks](docs/tt-006a-verification.md) passed 56 Python and 23 frontend tests. The workflow badge tracks `main`.

## Limitations

- Synthetic English, single-turn cases, limited sample size, related phrasing and repeated inspection limit generalization. Contrast was authored after earlier failures and is a targeted diagnostic.
- Grading covers proposed tool names. Arguments, permissions, execution outcomes and multi-turn task completion remain untested. A passing benchmark never authorizes an action.
- Client latency includes network time and excludes deliberate request pauses. No production load, cost or comparable Qwen timing study is claimed.
- HTTP has no authentication and is intended for loopback. The Ollama adapter has mocked contract tests only.

## Supporting documentation and attribution

- [Visual walkthrough](docs/interview.md)
- [Architecture](docs/architecture.md) and [setup/reproduction](docs/development.md)
- [Original Qwen experiment](docs/experiment.md), [GPT-OSS benchmark](docs/hosted-benchmark.md), [Contrast](docs/tt-004-contrast.md)
- [Historical cloud verification](docs/verification.md), [Windows baseline](docs/windows-check.md), [Docker verification](docs/tt-005a-verification.md)
- [Model, font and icon credits](docs/attribution.md)

## License

ToolTrial’s original code and documentation are available under the [MIT License](LICENSE). Third-party components retain their own licenses. See the [attribution guide](docs/attribution.md) for model and asset notices. The repository contains no model weights.
