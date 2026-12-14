# ToolTrial · Codex handoff

## Goal

ToolTrial is a standalone public portfolio project. Use synthetic data only and keep it separate from other projects. Explain decisions and provide reproducible evidence for each change.

## First Windows session

**Recommended agent** Codex, current default coding model, medium reasoning, low complexity. Normal CPU use. Brave, ChatGPT, the monitor and other regular apps can stay open. No Docker, model inference or additional subscription is needed for this session.

When asked for the Windows handoff, do the following directly.

1. Check the folder, Git status if present, PowerShell version, Python launcher and installed Python versions. Read README.md and docs/verification.md. Preserve any existing edits. Use a project-local .venv. Prefer Python 3.12 and try 3.11 if necessary. Do not change machine policies or use global installs.
2. Install requirements into .venv. Use the commands in README.md if the script cannot run. Run the unit suite, standard CLI gate, intentional failure and challenge replay. The PostgreSQL test skips unless TOOLTRIAL_TEST_DATABASE_URL is set for a disposable database. Verify the failure is exit 1 with tc013, not a setup failure.
3. Start FastAPI on loopback port 8011, using a free alternate port if occupied. Enable TOOLTRIAL_SPANS=local-spans.jsonl. Use SQLite by default. Keep the server available locally. Never reuse credentials from another project.
4. Check GET /, POST /runs for qwen and qwen-few on the standard suite, and GET /runs/compare. Expect a gain of 19 correct decisions, 23 fixes, 5 regressions and 4 new wrong write proposals. Show the local URL. Explain why overall accuracy can hide regressions.
5. Document the environment, executed commands, results and any blockers in docs/windows-check.md. Do not claim Windows, Docker, live Ollama or hosted CI passed without evidence. Do not push, publish, change accounts or spend money.

## Next meaningful experiment

After the baseline is reproduced, design a separate test set of quoted requests, negations and ambiguous actions with labels decided before the experiment. Diagnose unsupported-06 without editing its label. Compare a candidate against the unchanged standard and challenge suites. Avoid hard-coding a phrase or case ID. Report both false write proposals and lost correct calls. Preserve original evidence. A better average alone is insufficient.

## Working rules

- Include model/effort, scope and local resource needs at the start of new engineering prompts. Use high reasoning for evaluation methodology or difficult debugging.
- Keep tool execution disabled. Store no employer or personal support data. Keep model weights, private traces, secrets and local databases out of Git.
- Preserve the four original Qwen captures. A replay is not fresh inference. Run new models into a separate directory. Do not download models for routine checks.
- For UI changes edit tooltrial/dashboard.html, then regenerate ToolTrial.html and test its parity with Python. Keep the offline experience usable.
- Report exactly what changed, the tests actually executed and the remaining uncertainty. Propose the smallest next step.
