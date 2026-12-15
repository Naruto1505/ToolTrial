# Hosted tool selection with Groq

The command-line runner asks GPT-OSS 120B to choose a function from ToolTrial's synthetic support catalog. It runs independently of the web servers and uses the existing Python grader. It never invokes a proposed function. It does not add a public endpoint or change either dashboard.

The provider checks below describe TT-003A-1. Subsequent TT-003C captures are covered in the [hosted benchmark](hosted-benchmark.md). TT-003D added offline replay in React and FastAPI. Live access remains CLI-only.

## First check on Windows

From the repository root, use the project's existing Python environment.

```powershell
.\.venv\Scripts\python.exe -m unittest tests.test_hosted -v
.\.venv\Scripts\python.exe -m tooltrial.hosted smoke
```

Both commands work offline. The hosted tests simulate provider responses in memory. The preview lists three synthetic prompts and requires no key.

| Case | Intent | Expected proposal |
| --- | --- | --- |
| tc013 | Ask about an existing refund | check_refund |
| tc019 | Request a new refund | issue_refund |
| tc065 | Explicitly reject a refund | No function |

These cases exercise the integration. Three outcomes cannot establish general model accuracy.

## Windows verification · 15 December 2026

TT-003A-1 ran locally with Python 3.11.4 in the existing virtual environment on the TT-002F feature branch. The downloaded package matched SHA-256 `df480eae50b36875e9e4d3bf24574816a18c0a981eb8a0c75c6e29fe8a4dc2bb` before extraction. The original ten tests passed. Five additional tests cover the offline CLI, explicit flag selection, hidden input, unsafe or ambiguous responses and interruption recovery.

**Provider testing was mocked.** No real credential was read and no provider request was sent. Live model availability, account access, quota, request compatibility, actual response format and model quality were unverified at that stage.

| Check | Observed result |
| --- | --- |
| Hosted adapter | 15 tests passed using HTTPX MockTransport and synthetic credentials. Smoke and both full suites exercised mocked responses. |
| Full Python discovery | 42 passed, one disposable PostgreSQL test skipped |
| Offline preview | Smoke, standard and challenge exited 0 with 3, 72 and 32 prompts. Both full lists matched dataset ID order. No hosted output folder was created. |
| Regression checks | Standard gate exited 0 at 50/72 with zero wrong writes. Intentional fixture exited 1 for tc013 at the same accuracy. Recorded challenge gate passed at 13/32 with 14 wrong writes. |
| Existing application | 17 Vitest tests passed and TypeScript compilation passed. Chrome exercised the React overview in browser and connected modes and verified the Python prediction for a refund lookup. Both loopback dashboards returned HTTP 200. |
| Integrity | All nine evidence files matched main byte for byte, including 208 recorded Qwen decisions. The data directory and original HTML dashboards matched main. Git ignored the hosted capture, report and decision export paths. |

Additional reproduction commands from the project root follow. The final command intentionally exits 1.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m tooltrial.hosted standard
.\.venv\Scripts\python.exe -m tooltrial.hosted challenge
.\.venv\Scripts\python.exe -m tooltrial eval --threshold 0.45 --against data/reference.json --max-wrong-writes 0 --min-correct 50
.\.venv\Scripts\python.exe -m tooltrial --suite challenge score evidence/qwen-few-challenge.jsonl --min-correct 13 --max-wrong-writes 14
.\.venv\Scripts\python.exe -m tooltrial score examples/regression.jsonl --against data/reference.json
```

The adapter is CLI-only. Preview and replay construct no HTTP client. Only the full `--live` flag enables requests. Hidden entry stops if the terminal cannot suppress echo. Provider errors use fixed messages. Unexpected model responses, malformed legacy call fields and echoed credentials in proposed names cannot be recorded as valid decisions. The tests checked recovery after an interruption with a completed checkpoint. A request interrupted before its checkpoint is written may still count against quota.

## Opt in to one live check

Check [Groq account limits](https://console.groq.com/settings/limits) for access to `openai/gpt-oss-120b` and sufficient free quota. If the account is paid, requests may incur charges. The runner cannot determine account billing. For a free-only experiment, stop if access requires payment. Create a dedicated key at [Groq Console](https://console.groq.com/keys). Run this in your own interactive terminal.

```powershell
.\.venv\Scripts\python.exe -m tooltrial.hosted smoke --live
```

Paste the key only at the hidden prompt. Never put it in a chat, source file, command argument or screenshot. The runner sends one HTTPS request per remaining case to Groq, up to three for this check. It waits 12 seconds between requests and never retries automatically. Only the routing instructions, tool definitions, one synthetic prompt per call and generation parameters are sent as the request body. Labels, history, training data and Playground messages stay local.

For each case, compare the expected action with the proposed tool. A valid but wrong proposal is a model error. An authentication, transport or response format problem stops the run with exit code 2. A completed run exits 0 even when the model makes mistakes.

## Replay and recovery

```powershell
.\.venv\Scripts\python.exe -m tooltrial.hosted smoke --replay
```

Replay grades the local decisions without network access. Each mode has a separate folder under `local-results/hosted/` with a checkpoint named `capture.json` and a completed `report.json`. Keep these files ignored. The checkpoint contains the dataset and template fingerprints, model identifier, decisions, UTC times, latency, and available token counts. It excludes the key, raw provider messages, tool arguments and reasoning.

Use one terminal per run. A second live invocation resumes from the first unsaved case or refuses a complete capture. If a request timed out, it may have counted against quota. For HTTP 429 wait until quota is available before resuming. For 401 or 403 check the key and model access. Never change the pinned dataset hashes to bypass a mismatch. An interruption between the last checkpoint and report writing can leave a full capture without a report. Use replay to inspect the score. Archive the entire mode folder before an intentional fresh replicate.

## Benchmark protocol

The optional modes `standard` and `challenge` use 72 and 32 independent requests respectively, in addition to the smoke test. Preview each without flags first. Use the same explicit live flag only when ready and within quota. Run the suites separately. Full suites also export `decisions.jsonl`, which works with the existing CLI. For example, after a completed standard run, use

```powershell
.\.venv\Scripts\python.exe -m tooltrial score local-results/hosted/standard/decisions.jsonl --against data/reference.json
```

The existing gate may return exit 1 for genuine regressions. A full hosted report includes deltas and case-level regressions relative to the 0.45 classifier. The smoke run is never treated as a full suite.

Each request uses native function calling with automatic tool choice. We grade exact tool names and preserve multiple calls and unknown names for the grader. Arguments and execution are outside the benchmark. A clean stop with the exact text NO_TOOL is the specified abstention. Truncation, refusals and other free text are protocol failures. The run stops rather than counting them as correct abstentions. Report any such failures alongside results. Temperature zero does not guarantee identical future outputs.

Earlier Qwen captures used a different model and constrained label generation. Report comparisons as differences between complete configurations. They cannot isolate the effect of model size or prompting alone. Keep Qwen evidence files unchanged.

## Provider references

- [Local function calling](https://console.groq.com/docs/tool-use/local-tool-calling)
- [Chat completions](https://console.groq.com/docs/api-reference)
- [Rate limits](https://console.groq.com/docs/rate-limits)
