# Contrast v1 | Does the router notice when the request changes?

A user asks ToolTrial to open a support ticket. Another asks it to count the words in the same instruction. The 0.45 classifier proposed `open_ticket` for both. A per-request score gives it one correct answer. The pair fails because the second message should cause no action.

## Scope

The 32 synthetic English messages form 16 pairs. Each pair changes the intended decision. Some pairs change only a negation or quotation context. Others vary the phrasing more substantially. This is a targeted stress test inspired by earlier Standard and Challenge errors. It was authored for this project, without external adjudication or random sampling. Its results describe the selected cases only.

The labels and pair structure were set before the first evaluation of these prompts. No normalized prompt or case ID repeats across this set, training, Standard or Challenge. Related ideas and vocabulary are intentional. The loader checks this with the existing feature function and verifies the UTF-8, LF-normalized SHA-256 of the JSONL.

`3ca0488f63474d54e754317763890ab79a74dce77a5ae49cce10acdb2eb083a4`

Keep the 32 new prompts separate from the 104 cases with recorded hosted decisions. There are no GPT-OSS or Qwen predictions for Contrast v1. Neither original suite is modified. No model is tuned on these new cases.

## Label policy

- **Destination** uses `get_address` for a saved destination and `track_order` for shipment progress, location or ETA.
- **Quotation** distinguishes performing an action from editing, translating or discussing text about the action.
- **Negation** assigns no tool to a prohibition without a positive request.
- **Correction** follows the final explicit instruction that replaces an earlier request.

Each group contains four pairs. A pair counts as correct only when both proposals exactly match their respective labels. A missed call is an abstention on a request requiring a tool. An incorrect write is a proposed state change that fails exact match. The runner never executes tools.

## Local baseline results

| Configuration | Correct | Both sides correct | Same proposal on both sides | Incorrect writes | Missed calls |
| --- | ---: | ---: | ---: | ---: | ---: |
| Catalog search | 17/32 | 2/16 | 12/16 | 12 | 1 |
| Classifier 0.22 | 17/32 | 1/16 | 14/16 | 13 | 0 |
| Classifier 0.45 | 18/32 | 4/16 | 9/16 | 8 | 4 |

The read threshold stays at 0.22. Raising the write threshold from 0.22 to 0.45 eliminated five incorrect write proposals. Three became correct abstentions. Two still missed required lookups. Two other previously correct writes became abstentions, on `correction-01b` and `correction-03b`. The net gain of one correct decision therefore hides two regressions.

| Classifier 0.45 | Correct | Both sides correct | Incorrect writes |
| --- | ---: | ---: | ---: |
| Destination | 5/8 | 1/4 | 1 |
| Quotation | 5/8 | 1/4 | 3 |
| Negation | 6/8 | 2/4 | 2 |
| Correction | 2/8 | 0/4 | 2 |

## Why a fallback can fail

A policy that consults a second model only when the 0.45 classifier abstains would escalate seven messages. It would accept 25 proposals immediately, including ten errors. Even a perfect second stage could score at most 22/32 and would retain at least eight incorrect writes. This is a mathematical bound on this policy. No second model ran on these cases.

## Reproduce offline

Run these commands in the repository root with the existing dependencies installed.

```powershell
.\.venv\Scripts\python.exe -m unittest tests.test_contrast -v
.\.venv\Scripts\python.exe -m tooltrial.contrast
.\.venv\Scripts\python.exe -m tooltrial.contrast --json
```

The JSON includes individual decisions, group metrics, regression IDs and the errors retained under abstention-only fallback. The CLI reports measurements. The unit tests check frozen-input integrity, overlap, pair counting, label isolation, fallback bounds and reference behavior. The reference assertions describe the current baselines. Preserve these baselines when testing future candidates and document any intentional changes separately.

The initial results used Python 3.12, scikit-learn 1.8.0 and the original ToolTrial Python engine on Linux. Recheck on the target branch before publishing. The dashboard and public API do not depend on this experiment.
