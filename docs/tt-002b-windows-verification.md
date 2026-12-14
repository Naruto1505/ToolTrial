# TT-002B-1 · Windows verification

14 December 2026 · Branch `feat/react-frontend` · Base `32fd2e6`

The supplied frontend was extracted one directory too deep. Moving the intact folder to `frontend/` put it beside ToolTrial.html, data and evidence. The approved design, engine, lockfile, Python application and benchmark files required no edits.

## Reproduce the checks

Windows with PowerShell 7.6.9, Node 24.22.3, npm 10.8.1, Python 3.11.4 in the existing virtual environment, Playwright 1.66.0 and Chrome 158.0.8127.108. The default Node 20.11.1 was below the package range `^20.19.0 || >=22.12.0`. An existing Node 24 runtime and npm launcher were selected through the session PATH. No global installation or persistent PATH change was made.

Start in the project root. Check that the frontend shell resolves a compatible Node and npm. If multiple installations are present, use `Get-Command node,npm.cmd -All` to locate them and put the compatible runtime and npm launcher first in that shell's PATH. Use the same PATH for parity and development.

```powershell
Set-Location frontend
node -v
npm.cmd -v
npm.cmd ci
npm.cmd test
npm.cmd run build
..\.venv\Scripts\python.exe verify-parity.py
npm.cmd run dev
```

Vite 7.3.8 served [React](http://127.0.0.1:5173/) and the original [FastAPI dashboard](http://127.0.0.1:8011/) stayed on its existing port. Both returned HTTP 200. The development server was started in a hidden background process. Skip the last command while it is running.

From a second terminal at the repository root, use the existing Python environment. For the optional offline browser test set CHROME_PATH to the installed Chrome executable or use Playwright Chromium.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m tooltrial eval --threshold 0.45 --against data/reference.json --max-wrong-writes 0 --min-correct 50
.\.venv\Scripts\python.exe -m tooltrial score examples/regression.jsonl --against data/reference.json
.\.venv\Scripts\python.exe -m tests.check_browser
```

## Results

| Check | Observation |
| --- | --- |
| Locked installation | 131 packages installed. Funding and audit requests disabled for this session. |
| Vitest | 11 tests passed across two files. |
| Production build | TypeScript and Vite passed. Vite ignored two Lucide use-client directives. |
| Classifier parity | All 8,216 decisions agreed across 72 standard and 32 challenge cases at 79 thresholds from 0.22 through 1.00. |
| Evidence | Compared all nine evidence files byte for byte against main. Snapshot preparation validated both suites, fingerprints and 208 recorded Qwen decisions. |
| Qwen replay | Standard improved from 20 to 39 correct with 23 fixes, four lost correct decisions, four new wrong writes and five distinct regressions. Challenge improved from 7 to 13 correct with two new wrong writes. |
| Python suite | 20 passed and the disposable PostgreSQL test skipped. The first MCP stdio test timed out during installation. The full suite passed on rerun after installation with the original timeout. |
| Gate and fixture | Gate exited 0 with 50/72 correct, zero wrong writes and no regressions. The deliberate fixture exited 1 with tc013 and unchanged accuracy. |
| Portable HTML | Opened ToolTrial.html offline, checked standard rows and switched to the challenge replay. The original browser suite also passed at 390 and 1250 px with 5,688 matching decisions on the rendered template. |

## Desktop and mobile review

Playwright exercised Chrome at 1440 × 1000 and 390 × 844. All five sections fit the viewport width. Both runs completed without uncaught page errors. The mobile check used a narrow browser viewport. Physical devices and other browsers were outside this check.

| Section | Actions verified |
| --- | --- |
| Overview | Opened the default Qwen comparison, verified five regressions in the JSON export and navigated via the sidebar and mobile menu. |
| Playground | Typed a refund lookup, changed the request, moved the write threshold between 0.22 and 1.00 and checked the changed proposal in downloaded JSON. Used light and dark themes. |
| Evaluations | Opened the five regressions, searched for tc018, inspected the matching case and sent the prompt to Playground. |
| Experiments | Saved the challenge comparison, refreshed, restored the saved entry and verified the exported suite. |
| Datasets | Checked the 32 challenge cases and 120 training prompts through JSON exports, then returned to standard. |

The local review gallery is `local-results/tt002b/index.html`. Its ten PNGs use the prefixes `desktop-` and `mobile-` followed by overview, playground, evaluations, experiments or datasets. The screenshots, local Playwright check, logs, generated snapshot, dependencies and build output stay outside Git.

## Remaining integration work

React runs in the browser with a generated snapshot. Saved comparisons use origin-specific browser storage. Future work could connect history to FastAPI while retaining dataset fingerprint checks and distinguishing local saves from database records. The production bundle was built and interactive testing used the development server. No hosted inference, model downloads, tool execution, deployment or merge took place.
