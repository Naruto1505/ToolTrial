# Recorded GPT-OSS 120B benchmark

On these 104 synthetic, single-turn support requests, the recorded model selected the expected tool or correctly abstained 103 times. Its one error was a read. The experiment measures **tool-name selection**. It establishes neither production reliability nor argument correctness, execution safety or general AI capability.

## Method

TT-003C used Groq's `openai/gpt-oss-120b` with native function calling. Each request included the routing instructions, ten tool descriptions with empty argument schemas and one synthetic message. Expected labels were withheld. The instructions requested at most one function, explicit intent for writes and `NO_TOOL` for abstention. No proposed function ran. Tool choice was automatic, temperature 0, reasoning effort low, reasoning output disabled, completion limit 512 tokens and streaming disabled. These were separate requests with no conversation history.

TT-003D independently rescored the existing recordings offline. A correct grade requires the expected name alone or an empty list when the expected action is none. A wrong write is a proposed state change that fails the grade. A regression is a lost correct decision or a newly incorrect write, counted once per case. Abstentions can be correct.

Search uses TF-IDF similarity. Both classifier configurations use the same trained logistic model and 0.22 read cutoff. The adjustable write cutoff is 0.45 here. The [Qwen experiment](experiment.md) used Qwen2.5-0.5B-Instruct Q4_K_M and grammar-constrained label generation on CPU. The two variants differed by eleven in-context examples. Model size, supervision, prompt and output mechanism differ across configurations. These measurements cannot isolate the effect of any one factor.

## Regraded decisions

| Configuration | Standard correct | Wrong writes | Challenge correct | Wrong writes |
| --- | ---: | ---: | ---: | ---: |
| Catalog search | 38/72 | 15 | 9/32 | 17 |
| Classifier 0.22 | 61/72 | 5 | 15/32 | 7 |
| Classifier 0.45 | 50/72 | 0 | 14/32 | 1 |
| Qwen zero-shot | 20/72 | 33 | 7/32 | 18 |
| Qwen eleven-shot | 39/72 | 13 | 13/32 | 14 |
| GPT-OSS 120B recorded | 72/72 | 0 | 31/32 | 0 |

GPT-OSS scored 100% on Standard and 96.875% on Challenge. Each suite had 12 abstentions, all correct, and zero unknown tools. Relative to classifier 0.45 the gains were 22 and 17 correct decisions respectively, with no regressions. On Standard, Qwen eleven-shot gained 19 over zero-shot but introduced five regressions including four new wrong writes. Quick guide opens either comparison.

| Challenge category | Correct | Abstentions | Wrong writes |
| --- | ---: | ---: | ---: |
| Negation | 7/8 | 3 | 0 |
| Correction | 8/8 | 1 | 0 |
| Typo | 8/8 | 0 | 0 |
| Unsupported | 8/8 | 8 | 0 |

### The incorrect read

> Please show where my order is going without editing it.

In React, select Challenge with GPT-OSS as candidate, open Evaluations and search for `negation-05`. The reference asks for the destination address (`get_address`). The recorded proposal was shipment tracking (`track_order`). “Where my order is going” could suggest either destination or tracking. The capture establishes the proposal only. The label and decision remain unchanged. The baseline also missed this case, so the error appears under All errors and is absent from Regressions.

## Measured usage and latency

| Suite and UTC date | Requests | Input | Completion | Total tokens | Tokens/request | Mean ms | Median ms | P95 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Standard, 2026-12-14 | 72 | 34,289 | 2,368 | 36,657 | 509.13 | 460.07 | 312 | 1,265 |
| Challenge, 2026-12-15 | 32 | 15,341 | 1,009 | 16,350 | 510.94 | 503.97 | 492.5 | 875 |

Token totals sum the recorded input and completion counts. Each average is the arithmetic mean over all completed requests, including abstentions. The median averages the two middle observations for an even count. Nearest-rank P95 takes the one-based position `ceil(0.95 × n)` in ascending latency order. The client measured elapsed milliseconds around each request, including network time. The deliberate 12-second pauses between requests are excluded. Provider-only processing time, comparable timing for the other methods and monetary cost are unavailable. These small samples cannot predict service latency under load.

## Retrospective offline simulation

The policy was devised after reviewing Standard results. Keep every nonempty proposal from classifier 0.45. On abstention only, substitute the GPT-OSS decision with that ID. Routing uses no expected labels. Score the completed list with the original grader. Estimated token use sums recorded tokens only for substituted requests. Request reduction is one minus the substituted fraction. The policy is separate from the six dashboard configurations.

| Suite | Correct | Accuracy | Wrong writes | Abstained | Would request | Estimated tokens | Fewer requests |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Standard | 71/72 | 98.61% | 0 | 11 | 32 | 16,222 | 55.56% |
| Challenge | 25/32 | 78.13% | 1 | 7 | 18 | 9,227 | 43.75% |
| Combined | 96/104 | 92.31% | 1 | 18 | 50 | 25,449 | 51.92% |

Against GPT-OSS alone (103/104, 104 requests, 53,007 tokens), the simulation lost seven correct decisions. Standard lost `tc072`. Challenge lost `negation-02`, `correction-01`, `unsupported-03`, `unsupported-04`, `unsupported-06` and `unsupported-07`. The retained classifier proposal on `unsupported-06` introduced a wrong write. A fallback on abstention cannot repair confident mistakes. The reductions are retrospective estimates. No production savings were measured.

## Evidence and reproduction

The [manifest](../evidence/gpt-oss-120b.json) records the provider, model, generation settings, dataset and request-template SHA-256 fingerprints, dates, sanitized file hashes and six source hashes. The template fingerprint covers the sorted JSON request with an empty prompt. The [Standard](../evidence/gpt-oss-120b-standard.jsonl) and [Challenge](../evidence/gpt-oss-120b-challenge.jsonl) files retain only ordered case IDs, proposed names, input and completion counts and client latency. The loader validates these records before passing them to the same Python grader used elsewhere. Source hashes allow the capture holder to check the originals. Replay cannot authenticate a remote service or reproduce a future live response.

From the repository root on Windows with the project environment installed, run the following offline checks. They require neither credentials nor private captures.

```powershell
.\.venv\Scripts\python.exe -m unittest tests.test_recorded tests.test_comparisons -v
.\.venv\Scripts\python.exe -m tooltrial.hybrid
```

The second command prints hosted scores, usage, request latency and simulated routing results. With FastAPI running, use [Standard](http://127.0.0.1:8011/evaluate?router=gpt-oss-120b&suite=standard) or [Challenge](http://127.0.0.1:8011/evaluate?router=gpt-oss-120b&suite=challenge) for individual grades. The React workspace also replays both suites without FastAPI. See [Windows verification](tt-003d-verification.md) for parity and preservation checks.
