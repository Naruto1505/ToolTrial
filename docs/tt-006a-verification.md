# TT-006A · Portfolio preparation

## Presentation audit before changes

16 December 2026. Started from clean `main` at `a1a6c34`, tracking
`origin/main`, with seven commits. The local feature branch points to the same
implementation. Work is isolated on `docs/portfolio-preparation`.

- The README says hosted CI is unverified, although all three jobs passed in
  [run 49720663173](https://github.com/Naruto1505/ToolTrial/actions/runs/49720663173).
- Setup and experiment explanations are interleaved with historical “New in v2”
  material. The earlier portable demo dominates the presentation of the React app.
- No current React screenshots are tracked. The historical video must remain intact.
- The main results table omits the Challenge and recorded LLM configurations.
- Evaluations and Datasets both render “1 results”; the existing test preserves
  that typo. Related metric hints also use plural nouns for a count of one.
- Architecture details exist as prose but do not clearly separate browser replay,
  Python computation and the optional hosted CLI.
- No root project license is present. Third-party attribution needs a visible home.
- Historical verification reports describe their original scope accurately; keep
  those records and distinguish them from the current status.

## Scope and environment

Verification ran on 16–17 December 2026; final staged-file review completed on
19 December 2026. The implementation changes are limited to
React singular/plural labels in Evaluations, Datasets, summary and metric hints.
The original HTML template and portable export were not changed. Historical
reports received only a current-status pointer. No dependency pins, workflow,
Docker configuration, labels, thresholds or evaluation behavior changed.

Windows: PowerShell 7.6.9, project Python 3.11.4, Node 24.22.3, npm 10.8.1 and
installed Chrome 158.0.8127.108. Docker ran the production Python 3.12 image and
PostgreSQL 16. The existing app on port 8012 was preserved. A separate Compose
project, `tooltrial-tt006a`, used a random loopback port and fresh volumes. A second
short-lived PostgreSQL container was used only by the Python tests and removed
afterward. No real credentials, existing comparison data or model weights were read.
The isolated screenshot stack is retained on loopback for local review; it is
separate from the existing demonstration stack.

## Executed checks

| Check | Actual result |
| --- | --- |
| `python -m pip check` | No broken requirements. Existing project environment used. |
| `python -m unittest discover -s tests -v` | **56 passed, zero skips**, including both PostgreSQL integration paths, SQLite, mocked hosted responses and MCP stdio. 139.851 seconds on the busy Windows host. |
| `npm.cmd test` | Final standard invocation: **23 passed in four files**, 14.13 seconds overall, original default timeouts. Two added parameterized tests cover zero, one and multiple matches in both result lists. |
| `npm.cmd run build` | Snapshot verification, TypeScript compilation and Vite production build succeeded. |
| `python verify-parity.py` from frontend | **8,216 classifier** decisions and **312 recorded** decisions matched Python by ID. |
| Packaged release checks in Docker | Standard passed at 50/72 with zero incorrect writes; intentional fixture exited **1** with exactly `tc013`. Challenge and all Qwen/GPT-OSS replays matched. Hybrid and Contrast assertions passed. |
| Independent six-configuration table | Recomputed all twelve suite/configuration rows from the Python engine and reviewed evidence. Every correct/write pair equals the README table. |
| Qwen Standard comparison | 23 fixes, four lost correct decisions, four new incorrect writes, five distinct regression cases; net gain 19. Some categories overlap. |
| Contrast integrity | Frozen digest `3ca0488f63474d54e754317763890ab79a74dce77a5ae49cce10acdb2eb083a4`; 18/32, 4/16 pairs, eight wrong writes; original fallback-bound tests passed. |
| Portable browser check | Offline controls/export passed at 390 and 1250 px; **5,688** decisions matched. |
| Production browser check | 1440 × 1000 desktop and 390 × 844 mobile passed: both suites, six configurations, themes, case inspection, Playground, exports, connected history, double-save protection, refresh/restore and outage recovery. Two local fonts loaded; no external requests, missing assets, uncaught errors or horizontal overflow observed. |
| Docker stack | Multi-stage build, Compose validation/startup and app/database health passed. API/SQL/trace assertions passed before and after restarting only the isolated app/database. Complete saved comparison hashes were identical. |
| Offline hosted smoke preview | Three synthetic cases (`tc013`, `tc019`, `tc065`), exit 0; no key or provider request. |
| Quick-start snippets | Windows generated-password `.env` configuration validated without printing credentials. POSIX OpenSSL snippet ran inside the Linux container and produced mode 0600. The full-stack startup, replay and restart paths ran on the isolated stack. No new macOS execution claim. |

Initial frontend runs hit five-second timing limits while other verification work
was running. One test edit also introduced an encoding error, which was corrected.
An intermediate run with command-only 30-second limits passed all 23 assertions.
The final ordinary `npm.cmd test` passed after competing work finished. No test
assertion or repository timeout setting was relaxed. Unexpected 500/409/422 log
lines in the Python suite are deliberate rollback, idempotency and validation tests.

## Media and privacy review

Twelve PNG screenshots show the real Docker-served React build, with fresh browser
contexts and only the two synthetic comparisons created by the production test.
They cover all requested views; the main README selects three images. A premature
history capture was rejected and replaced after waiting for the completed report.
Every final screenshot was visually reviewed. The PNGs contain only IHDR, IDAT and
IEND chunks: no EXIF, textual metadata, filesystem paths or account details.

The new [React video](ToolTrial-react-demo.webm) records actual Playwright-driven
application interactions with explanatory captions. It is **71.96 seconds**, at
**1440 × 1000**, WebM/VP9, **8,650,420 bytes**, with one video track and **no audio
track**. All distinct scenes were reviewed from decoded frames across the full
recording: refund proposal, six configurations, Standard, Challenge, negation-05,
Qwen regressions, tc018, recorded performance and synthetic saved history. Captions
explicitly identify recorded replay and no live inference. Metadata consists of
encoder identifiers and duration, without personal data. No notifications, browser
chrome, private history or credentials appear.

SHA-256: `4c203ff6d295bb9d15664dcf6c6854101d910879528bdee9252766600700d712`.

The original video, portable HTML and template, six data files and twelve evidence
files were compared byte-for-byte against `main`: **all 21 protected files are
unchanged**. The nine original evidence files remain part of that set. No raw
captures were promoted or regenerated. Screenshots are lossless PNGs (roughly
38–194 KB each), and the video uses browser-compatible VP9 compression. A local
review page and diagnostic logs remain ignored under `local-results/tt006a/`.

## Documentation validation

The README now leads with the tool-selection problem and current React overview,
then discloses setup, results, regression behavior, hybrid/Contrast limitations,
architecture and provenance. Detailed commands moved to the development guide.
The architecture diagrams were checked against the actual source and workflow.
Relative file links and Markdown anchors across the README, frontend guide and
all documentation were validated (95 local links/anchors); Markdown fences are balanced and `git diff
--check` passed. A local HTML README preview was rendered with Markdown installed
only in the ignored tooling folder.

Mermaid uses basic GitHub-compatible flowchart syntax. No Mermaid parser/renderer
was already available; automated Mermaid rendering remains **PENDING** for review
on an authorized GitHub branch or a future local renderer. Diagram source and
node/edge semantics were manually reviewed. This branch was not pushed, so there
is no new hosted CI or GitHub rendering claim. The existing main badge references
`check.yml` and can require authorized access while the repository is private.

## Dependency warning assessment

| Source | Current impact | Future risk and recommendation |
| --- | --- | --- |
| Starlette test client / HTTPX | Deprecation warning; all HTTP tests pass. | Track upstream test-client migration; test HTTPX2 compatibility in a separate dependency change rather than adding it merely to hide the warning. |
| MCP / Pydantic settings `lifespan` annotation | Incomplete forward-reference warning; HTTP and real MCP stdio tests pass. | Track the upstream settings/model definition fix; retain lifecycle tests when updating. No application workaround introduced. |
| Lucide `use client` directives in Vite | Two directives ignored in this client-rendered SPA; build and browser checks pass. | Reassess if introducing server rendering or upgrading the bundler; no broad upgrade or warning suppression. |
| Hosted `upload-artifact@v4` Node runtime notice | Nonblocking warning in the verified baseline hosted run. | Review the supported action runtime in a separate maintenance change and reverify actual artifact contents. Workflow unchanged here. |
| Floating Docker base tags / transitive Python dependencies | Tested build passes; not fully immutable resolution. | Consider digest pinning and a transitive lock in a separately verified reproducibility task. No claim that future resolution is identical. |

## Publication status

**IMPLEMENTED / VERIFIED:** current presentation, actual media, architecture source
review, grammar fixes, local test suite, evidence preservation and privacy review.
PNG and WebM files are explicitly treated as binary by Git attributes.
No new project license was selected. Attribution names Qwen, OpenAI, Groq,
Fontsource/Inter, JetBrains Mono and Lucide; pinned font/icon notices are included.

**PENDING:** owner license decision (MIT or Apache-2.0 are options), manual portfolio
review and Mermaid rendering. Public deployment and publication remain separate
work requiring authorization. The repository should not be described as open
source until a license is selected, or as production-proven after a demo deployment.

Recommended later repository description:
“Evaluation and regression testing for AI tool selection, with recorded LLM replay,
case-level write-risk analysis, a React dashboard and reproducible benchmarks.”

Suggested topics: `llm-evaluation`, `tool-calling`, `regression-testing`, `fastapi`,
`react`, `typescript`, `scikit-learn`, `postgresql`, `opentelemetry`, `docker`.

TT-006B should begin with owner review of the license and media, then define the
public demo's authentication, persistence, resource and provider-call boundaries.
A recorded-only demo needs no provider key. Verify the chosen deployment before
adding a live URL. No repository settings, billing, remotes or existing branches
were changed by this task; local commits stay on `docs/portfolio-preparation`.
