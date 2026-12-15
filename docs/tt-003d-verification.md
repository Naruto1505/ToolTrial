# TT-003D · Windows replay verification

15 December 2026 · `feat/react-frontend` · starting revision `e4ed3ce`. Windows with PowerShell 7.6.9, project Python 3.11.4, Node 24.22.3 on the session PATH, Vite 7.3.8, Vitest 4.1.12, Playwright and installed Chrome 158.0.8127.108. Existing dependencies were reused.

## Evidence audit

Before application edits, SHA-256 was recorded locally for each original capture, report and decisions file under the private Standard and Challenge directories. The [manifest](../evidence/gpt-oss-120b.json) gives all six fingerprints. The audit recomputed both dataset digests and the blank-prompt template digest with the original project code. Provider, model, template, suite and ordered IDs matched the capture and report. There were 72 and 32 unique, complete decisions with zero unknown names. Each decision matched the JSONL and each input plus completion count matched the reported total. All client latencies were positive.

Regrading through `Lab.score` matched every report row including its expected action, every summary field and the deltas and regression lists against classifier 0.45. GPT-OSS gained 22 and 17 correct selections with zero regressions. See the [benchmark report](hosted-benchmark.md) for all six methods, category breakdown, failure analysis and telemetry.

A field allowlist produced two JSONL files. Comparing every row back to the originals verified all 104 IDs, decision lists, token counts and latencies. The six private inputs still matched their pre-edit hashes. Direct byte comparison of the nine original evidence paths against the corresponding `git show main:<path>` blobs passed. The original four Qwen recordings, datasets and portable HTML were preserved. No API key was needed or accessed. TT-003D made no live provider requests. The earlier TT-003C recordings are the source of the hosted results.

## Reproduction and outcomes

Run from the repository root with the existing environment and a compatible Node runtime as described in the [frontend instructions](../frontend/README.md).

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m tooltrial eval --threshold 0.45 --against data/reference.json --max-wrong-writes 0 --min-correct 50
.\.venv\Scripts\python.exe -m tooltrial score examples/regression.jsonl --against data/reference.json
.\.venv\Scripts\python.exe -m tooltrial --suite challenge score evidence/qwen-few-challenge.jsonl --min-correct 13 --max-wrong-writes 14
.\.venv\Scripts\python.exe -m tooltrial.hybrid
$env:CHROME_PATH = 'C:\Program Files\Google\Chrome\Application\chrome.exe'
.\.venv\Scripts\python.exe -m tests.check_browser
Set-Location frontend
npm.cmd test
npm.cmd run build
..\.venv\Scripts\python.exe verify-parity.py
```

| Check | Observed result |
| --- | --- |
| Python discovery | 48 tests, 47 passed, one skipped for lack of a dedicated PostgreSQL database |
| Backend comparisons | All 30 ordered non-self pairs per suite at 0.67, 60 total. Separate checks included 0.45 and 0.73. SQLite run detail, comparison, restore and retry passed. A legacy five-entry chart acquired a sixth bar only in the response. |
| Standard gate | Exit 0, 50/72, zero wrong writes, no regressions |
| Intentional failure | Exit 1, only tc013 regressed. Accuracy stayed at 50/72 with one wrong write. |
| Challenge | Qwen eleven-shot gate passed at 13/32 with 14 wrong writes. The private offline command `python -m tooltrial.hosted challenge --replay` matched the public replay at 31/32 with zero wrong writes. |
| Hybrid | Offline simulation gave 71/72 and 25/32, 50 substituted requests and one wrong write overall |
| Frontend | 21 tests passed in four files, including rejection of tampered snapshot input. TypeScript compilation and Vite production build passed. |
| Parity | 8,216 classifier decisions across both suites and 79 thresholds. All 208 Qwen and 104 GPT-OSS decisions matched Python by ID. |
| Portable dashboard | Offline interface and export passed at 390 and 1250 pixels. All 5,688 Standard decisions matched Python. |

The first UI test run exposed an incorrect Qwen shortcut. After fixing the shortcut, some broad DOM queries timed out on Windows. Scoping button lookups to the sidebar and open dialog preserved role and name assertions. The passing run used the test script’s equivalent commands `node prepare-data.mjs` and `node node_modules/vitest/vitest.mjs run --maxWorkers=1` with unchanged default timeouts. Nonblocking warnings included the Starlette test client deprecation, a Pydantic settings warning about the lifespan annotation and Vite ignoring the Lucide client directive.

## Browser and persistence checks

Playwright drove headless Chrome at 1440 × 1000 and 390 × 844 with separate browser contexts. Temporary loopback Vite and FastAPI servers used ports 5181 and 8021, isolated SQLite and local traces. Browser requests were restricted to the test origin. Browser mode loaded with FastAPI stopped and made no API requests. The test switched suites, swapped the recorded model to baseline and back, opened both Quick guide comparisons, ran and saved locally, refreshed and restored. Qwen Standard showed 20 to 39 correct with five regressions.

Connected mode matched browser exports on both suites, including individual grades. The chart had six entries. Correct counts, wrong writes, recording disclosure, request metrics and suite switching passed in dark and light views. Searching Evaluations revealed the incorrect read on negation-05. Double submission created one saved pair with two linked runs. Connected history and JSON exports restored the same IDs and grades after refresh and a backend restart. No external requests, uncaught page errors or horizontal viewport overflow were observed. User history was excluded from automated saves.

Screenshots and the review gallery are local only under `local-results/tt003d/`. Open `index.html` for desktop and mobile captures of Overview, Standard, Challenge, performance, case details and Experiments.

For manual review, open [React](http://127.0.0.1:5173) and select Local session → Connected mode to use [FastAPI](http://127.0.0.1:8011/docs). Only the explicit CLI opt-in can request live inference. This verification excludes fresh inference, Windows PostgreSQL, Docker, hosted CI and public deployment.
