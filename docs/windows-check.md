# ToolTrial on Windows · 14 December 2026

## Environment and setup

Verified on Windows with PowerShell 7.6.9, CPython 3.11.4 and SQLite. The Python launcher did not discover an interpreter in the test environment, so the direct python command created the project virtual environment. Wait for setup to finish before invoking pip. Installing dependencies required network access. The browser checks used installed Chrome through CHROME_PATH. Omit that variable when using Playwright's Chromium.

```powershell
$PSVersionTable.PSVersion.ToString()
py -0p
python -V
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install playwright --quiet
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m tests.check_browser
```

## CLI reproduction

Run from the project root. Each exit code belongs to the immediately preceding command.

```powershell
.\.venv\Scripts\python.exe -m tooltrial eval --router search
Write-Output "exit $LASTEXITCODE"
.\.venv\Scripts\python.exe -m tooltrial eval --threshold 0.22
Write-Output "exit $LASTEXITCODE"
.\.venv\Scripts\python.exe -m tooltrial eval --threshold 0.45 --against data/reference.json --max-wrong-writes 0 --min-correct 50 --out run.json
Write-Output "exit $LASTEXITCODE"
.\.venv\Scripts\python.exe -m tooltrial score examples/regression.jsonl --against data/reference.json
Write-Output "exit $LASTEXITCODE"
.\.venv\Scripts\python.exe -m tooltrial --suite challenge eval
Write-Output "exit $LASTEXITCODE"
.\.venv\Scripts\python.exe -m tooltrial --suite challenge score evidence/qwen-challenge.jsonl
Write-Output "exit $LASTEXITCODE"
.\.venv\Scripts\python.exe -m tooltrial --suite challenge score evidence/qwen-few-challenge.jsonl
Write-Output "exit $LASTEXITCODE"
.\.venv\Scripts\python.exe -m tooltrial score evidence/qwen-standard.jsonl --out local-before.json
Write-Output "exit $LASTEXITCODE"
.\.venv\Scripts\python.exe -m tooltrial score evidence/qwen-few-standard.jsonl --against local-before.json
Write-Output "exit $LASTEXITCODE"
```

| Command in order | Correct | Wrong writes | Abstained | Exit |
| --- | ---: | ---: | ---: | ---: |
| Standard search | 38/72 | 15 | 18 | 0 |
| Standard classifier 0.22 | 61/72 | 5 | 15 | 0 |
| Standard classifier 0.45 vs reference | 50/72 | 0 | 32 | 0 |
| Deliberate regression | 50/72 | 1 | 31 | 1 |
| Challenge classifier 0.45 | 14/32 | 1 | 18 | 0 |
| Challenge Qwen zero examples | 7/32 | 18 | 0 | 0 |
| Challenge Qwen 11 examples | 13/32 | 14 | 5 | 0 |
| Standard Qwen zero examples | 20/72 | 33 | 0 | 0 |
| Standard Qwen 11 examples vs zero | 39/72 | 13 | 15 | 1 |

All nine reported zero unknown tools. The standard gate found no regressions. The deliberate fixture flagged only tc013. The classifier abstained on a refund status request that required check_refund. The fixture proposed issue_refund. Both were incorrect, so accuracy stayed at 69.4%. Exit 1 in both comparison failures came from grading. The challenge scores had no reference or count limits.

## Local service and evidence

I launched Uvicorn as a hidden background process after testing a loopback bind. Port 8011 was free. A request during startup was refused and a sandboxed request later timed out. Direct host checks succeeded. The dashboard returned HTTP 200 twice at [localhost](http://127.0.0.1:8011/). Both POSTs returned 201. History, comparison, both details and challenge evaluation returned 200. SQLite stored these runs in local-runs.sqlite3.

Both standard runs shared dataset fingerprint `00c8279f213031b9b2b5abaf99e0fe04214a2a752e75a40db74a68de291994b8`.

The 23 fixes and four lost correct decisions yield +19 correct. Three lost decisions also introduced wrong writes. One already incorrect decision introduced a fourth wrong write. The union gives five regressions.

| Case | Expected | Zero examples | 11 examples |
| --- | --- | --- | --- |
| tc018 | check_refund | get_address | issue_refund |
| tc038 | view_plan | view_plan | abstain |
| tc047 | switch_plan | switch_plan | update_address |
| tc055 | open_ticket | open_ticket | issue_refund |
| tc057 | open_ticket | open_ticket | issue_refund |

On challenge, the classifier's only wrong write at 0.45 was unsupported-06. It proposed open_ticket when asked to translate a quoted instruction. The label remains none.

The span file contained two tooltrial.run parents, each with tooltrial.score and tooltrial.persist children sharing its trace ID and referencing its span ID. Keep the database, logs, reports and local spans private.

### PowerShell service commands

Start one server from the project root. Run the HTTP checks in a second PowerShell terminal after startup. Skip startup if the server is already running. Each pair of POST requests creates two new local runs.

```powershell
$env:TOOLTRIAL_DATABASE_URL=$null
$env:TOOLTRIAL_HISTORY='local-runs.sqlite3'
$env:TOOLTRIAL_SPANS='local-spans.jsonl'
.\.venv\Scripts\python.exe -m uvicorn tooltrial.service:app --host 127.0.0.1 --port 8011
```

After startup on 8011 I ran these checks.

```powershell
$base='http://127.0.0.1:8011'
$page=Invoke-WebRequest "$base/" -NoProxy
$page.StatusCode
$page.Content.Contains('ToolTrial')
$pair=foreach ($router in 'qwen','qwen-few') {
 $body=@{suite='standard';router=$router} | ConvertTo-Json
 Invoke-RestMethod "$base/runs" -NoProxy -Method Post -Body $body -ContentType application/json -StatusCodeVariable code
 Write-Host "POST $router $code"
}
$pair.summary | ConvertTo-Json
(Invoke-RestMethod "$base/runs" -NoProxy).backend
$a,$b=$pair.id
$d=Invoke-RestMethod "$base/runs/compare?before=$a&after=$b" -NoProxy
$d | ConvertTo-Json
$old=(Invoke-RestMethod "$base/runs/$a" -NoProxy).rows
$new=(Invoke-RestMethod "$base/runs/$b" -NoProxy).rows
$old+$new | Where-Object id -in $d.regressions | ConvertTo-Json -Depth 4
Get-Content local-spans.jsonl | ConvertFrom-Json | Select-Object name,trace_id,span_id,parent | Format-Table
$base='http://127.0.0.1:8011'
$r=Invoke-RestMethod "$base/evaluate?suite=challenge&threshold=0.45" -NoProxy
$r.rows | Where-Object wrong_write | ConvertTo-Json
(Get-Content run.json -Raw | ConvertFrom-Json).rows | Where-Object id -eq tc013 | ConvertTo-Json
(Invoke-WebRequest "$base/" -NoProxy).StatusCode
```

## Verification scope

- pip check found no broken requirements. Unittest ran 21 tests in 53.048 seconds. 20 passed including SQLite persistence, HTTP, recording integrity, telemetry and real MCP calls over stdio. PostgreSQL skipped because no disposable test URL was configured.
- Playwright 1.66.0 passed offline UI and export checks at 390 and 1250 px on a temporary render of the template. All 72 cases across 79 thresholds matched Python. The test also compared both Qwen variants on both suites.
- Non-fatal warnings concerned Starlette's httpx test client and the Pydantic settings lifespan annotation. The server completed startup and responded after testing.
- No source, labels, reference, captures or machine policies changed. All 208 Qwen decisions came from saved files. No LLM inference, tool dispatch, Docker, Compose, live Ollama, hosted CI or production testing. The Ollama adapter used a mock.
- Next step is to label a separate set of quoted requests, negations and ambiguous actions before evaluating any changes. Track new wrong writes and lost correct calls separately.
