# TT-004A · Contrast v1 on Windows

15 December 2026 · `feat/react-frontend` from `1738d88` · PowerShell 7.6.9, project Python 3.11.4, scikit-learn 1.8.0 and session-local Node 24.22.3. No new dependencies.

## Inputs and label review

The archive SHA-256 matched `1a86d7b9cef5a4bec7e750ea937a90b6eba863b91bbfc0c8308011c0c85690e1`. The [frozen data](../data/contrast-v1.jsonl) matched the archive byte for byte and the [experiment fingerprint](tt-004-contrast.md). Git preserves LF for this file.

All 32 prompts have unique IDs and normalized text. A second check using lowercase alphanumeric tokens found 256 unique IDs and 256 unique prompts across training, Standard, Challenge and Contrast. All four groups have four complete pairs, with distinct valid actions on each side. Only prompts enter ranking. The classifier still trains on the original 120 examples and ten catalog descriptions. Relabeling in-memory copies left all three configurations' proposals unchanged. The benchmark also passed with socket connections blocked.

The labels follow the supplied policy. One qualification concerns `destination-01a` and `destination-03a`. The printed label or waybill could differ from the current saved address. The catalog offers a destination lookup and no historical label reader, so `get_address` is a reasonable intent label. This test cannot establish whether the saved record matches a physical label. No gold labels changed.

## Reproduction

Run from the repository root with the existing environment.

```powershell
.\.venv\Scripts\python.exe -m unittest tests.test_contrast -v
.\.venv\Scripts\python.exe -m tooltrial.contrast
.\.venv\Scripts\python.exe -m tooltrial.contrast --json
```

I reran the original Python router one prompt at a time in reverse order, then independently counted exact matches, complete pairs, unchanged proposals, incorrect writes and missed calls. All 96 proposals and all group and overall counts matched the JSON report. Each cell below gives **correct requests out of eight / complete pairs out of four / incorrect writes**.

| Group | Search | Classifier 0.22 | Classifier 0.45 |
| --- | ---: | ---: | ---: |
| Destination | 4 / 1 / 2 | 5 / 1 / 1 | 5 / 1 / 1 |
| Quotation | 4 / 0 / 4 | 4 / 0 / 4 | 5 / 1 / 3 |
| Negation | 4 / 0 / 4 | 4 / 0 / 4 | 6 / 2 / 2 |
| Correction | 5 / 1 / 2 | 4 / 0 / 4 | 2 / 0 / 2 |

At 0.45 the classifier proposed cancellation for a tracking request that explicitly asked to leave the order alone (`destination-02a`). It still proposed opening a ticket for a word-count request (`quotation-01b`). All four missed required calls occurred on corrections. Raising the write threshold fixed `quotation-03b`, `negation-01a` and `negation-03a`. Two correct writes became abstentions (`correction-01b` and `correction-03b`). Two other wrong writes became missed reads (`correction-03a` and `correction-04b`).

An abstention-only policy keeps 25 proposals, including 10 errors. It forwards seven cases, three of which already have the correct no-tool decision. Even perfect fallback yields at most 15 + 7 = 22 correct and leaves eight incorrect writes. This bound uses no second-stage predictions. No Qwen or GPT-OSS results exist for Contrast.

## Regression checks

| Check | Windows result |
| --- | --- |
| Contrast tests and CLI | Six tests passed. Both CLI formats reproduced the supplied results. |
| Python discovery | 53 passed, one dedicated PostgreSQL test skipped. Tests used isolated SQLite. |
| React | 21 Vitest tests passed in four files. TypeScript and Vite passed with two nonblocking Lucide directive warnings. |
| Parity | 8,216 classifier, 208 Qwen and 104 GPT-OSS decisions matched Python. |
| Standard gate | Exit 0, 50/72, zero incorrect writes. Intentional fixture exited 1 for tc013 alone at 50/72. |
| Qwen replay | Zero-shot and eleven-shot scored 20/72 and 39/72 on Standard, 7/32 and 13/32 on Challenge. |
| GPT-OSS replay | 72/72 and 31/32 with zero incorrect writes. No new inference. |
| Original hybrid simulation | 71/72 and 25/32, 50 substitutions, 25,449 estimated tokens and one incorrect write overall. |
| Integrity | Byte comparisons passed for all nine original evidence files against main and all 12 evidence plus five original data files against TT-003D. All six private hosted files matched the manifest hashes. |

The [previous verification](tt-003d-verification.md) lists the Python regression commands. For the frontend I ran the package scripts' underlying commands from `frontend` with the existing dependencies.

```powershell
node prepare-data.mjs
node node_modules/vitest/vitest.mjs run --maxWorkers=1
node node_modules/typescript/bin/tsc --noEmit
node node_modules/vite/bin/vite.js build
..\.venv\Scripts\python.exe verify-parity.py
```

## Packaging and TT-005

The repository runs from source with pinned requirements. `pyproject.toml` configures Ruff only. The Dockerfile already copies the data and Python directories. Two narrow exceptions in `.dockerignore` admit the CLI and frozen input. Existing CI discovers the new Python tests automatically. No services, application routes, dashboard methods or workflows changed.

TT-005 should build and run the image, verify the contrast CLI and fingerprint inside it, then exercise Compose health, isolated PostgreSQL persistence across restart and trace-volume writes. Verify the hosted workflow on Linux, including the database test, gates, portable browser checks and artifacts. The current workflow builds an image but does not start it or run React checks. Add and verify a compatible Node job for locked installation, Vitest, TypeScript, Vite and parity. No Docker, hosted CI, deployment or publication was attempted here.
