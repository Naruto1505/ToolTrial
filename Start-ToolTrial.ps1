$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
function Invoke-ToolTrialPython {
    & ".\.venv\Scripts\python.exe" @args
    if ($LASTEXITCODE -ne 0) {throw "ToolTrial Python command failed. See the output above."}
}
if (!(Test-Path .\.venv\Scripts\python.exe)) {
    if (Get-Command py -ErrorAction SilentlyContinue) {
        py -3.12 -m venv .venv
        if ($LASTEXITCODE -ne 0) {py -3.11 -m venv .venv}
    } else {python -m venv .venv}
    if ($LASTEXITCODE -ne 0) {throw "Install Python 3.12 and retry."}
}
Invoke-ToolTrialPython -m pip install -r requirements.txt
Invoke-ToolTrialPython -m unittest discover -s tests
$env:TOOLTRIAL_SPANS = Join-Path $PSScriptRoot "local-spans.jsonl"
Write-Host "Open http://127.0.0.1:8011 when the server is ready. Stop with Ctrl+C."
Invoke-ToolTrialPython -m uvicorn tooltrial.service:app --host 127.0.0.1 --port 8011
