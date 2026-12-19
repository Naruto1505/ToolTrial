# Verification record · v2

This is the historical v2 record. Later work verified Docker, recorded hosted
inference and the separate Contrast experiment; outstanding items below refer
to the original session. See the [current report](tt-006a-verification.md) and
[hosted CI run](https://github.com/Naruto1505/ToolTrial/actions/runs/49720663173).

## Verified on Windows · 14 December 2026

The [Windows report](windows-check.md) records the commands and case-level results for Python 3.11.4 and SQLite. Dependency checks passed. Of 21 tests, 20 passed and the dedicated PostgreSQL test skipped. Chrome matched Python on 5,688 decisions. Loopback HTTP checks confirmed run storage, comparison and local tracing. The standard gate passed and the deliberate regression returned exit 1 for tc013.

Replaying the four saved Qwen captures reproduced 20/72 and 39/72 on standard and 7/32 and 13/32 on challenge. Windows ran no fresh LLM inference.

## Verified in the cloud Linux environment

The code ran on Linux x86-64 with Python 3.12.16. Base requirements were installed into a fresh virtual environment. The optional inference runner and browser tools used separate environments.

| Check | Observed result |
| --- | --- |
| Dependency compatibility | pip check passed in the fresh environment |
| Python tests | 21 passed with PostgreSQL 16.2 available, including FastAPI validation, trace integrity, data splits, SQLite, PostgreSQL and MCP client/server calls over stdio |
| Browser | Offline Chromium at 390 and 1250 px tested filters, custom input, reset, exports and both Qwen captures for each suite |
| Inference parity | Browser and Python agreed for all 72 standard examples across 79 thresholds, or 5,688 decisions |
| Qwen CPU inference | Two prompt configurations across 104 synthetic cases, 208 actual model outputs |
| HTTP and database | Chromium accessed Uvicorn on loopback and compared two PostgreSQL-backed standard runs, observing 23 fixes, five regressions and four new wrong writes |
| OpenTelemetry | Local JSONL export verified parent and child IDs for scoring and persistence. Example in evidence/sample-spans.jsonl |
| Command-line gate | Correct reference passed. The deliberate regression fixture failed with tc013 and unchanged accuracy |
| Packaging | Python lint and workflow/Compose YAML parsing checked locally |

The included video is a captioned walkthrough of the app using a temporary local PostgreSQL database. The browser preview runs the TF-IDF and logistic regression models and replays saved Qwen decisions. It cannot run a fresh language model.

Both environments emitted non-fatal Starlette test client and Pydantic settings warnings. PostgreSQL tests require a dedicated disposable database.

## Implemented but unverified

The Dockerfile, Compose configuration and GitHub Actions workflow are included. Image builds, Compose startup and hosted workflow execution remain unverified. Only a mock exercised the Ollama HTTP adapter. No live hosted inference, public deployment or production traffic was tested.

## Planned experiment

Label a separate set of quoted requests, negations and ambiguous actions before testing a candidate. Keep both existing suites unchanged and report lost correct decisions alongside new wrong writes.
