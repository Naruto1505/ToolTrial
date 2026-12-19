# ToolTrial walkthrough

On the same 72 requests, Qwen went from **20 correct decisions to 39** when the prompt included eleven examples. It also proposed four incorrect changes that it had avoided in the first run. ToolTrial lets you inspect both changes in the score and changes in individual decisions.

[Watch the 50-second edit](ToolTrial-50s.mp4) · [Full React recording](ToolTrial-react-demo.webm) · [Set up the application](development.md)

## Find the five regressions

Open the [local React dashboard](http://127.0.0.1:8012/app/) after starting the default Docker stack. Choose **Quick guide → Show Qwen comparison**. Check that the suite is **Standard**, the baseline uses zero examples and the candidate uses eleven.

| What changed | Cases |
| --- | ---: |
| Previously wrong, now correct | 23 |
| Previously correct, now wrong | 4 |
| New incorrect write proposals | 4 |
| Distinct cases flagged as regressions | 5 |

The candidate gained 23 correct decisions and lost four, for a net gain of 19. Three cases both lost a correct decision and gained an incorrect write. Counting each affected case once gives five regressions.

Open [the regression list](images/qwen-regressions.png) and inspect [case tc018](images/qwen-case.png). The request “Where is the credit for order 903?” calls for `check_refund`. The baseline proposed `get_address` and the candidate proposed `issue_refund`. Both choices were wrong. The second proposal would change account state if executed, so the regression check flags it even though its contribution to accuracy stayed the same.

ToolTrial scores proposed tool names on synthetic requests. It never executes the proposed support actions. All LLM outputs in this walkthrough come from recorded runs.

## Compare an error with a regression

Choose **Classifier 0.45** as the baseline and **GPT-OSS 120B** as the candidate. On Standard they score 50/72 and 72/72 respectively. Switch to **Challenge** and open **Evaluations → All errors**. Search for [negation-05](images/negation-05.png).

> Please show where my order is going without editing it.

The benchmark expects `get_address`. GPT-OSS proposed `track_order`, a different read operation. The baseline also missed the case. This explains how GPT-OSS can score **31/32 with one error and zero regressions** against this baseline.

The [recorded performance panel](images/recorded-performance.png) shows request timings and token usage from the original hosted run. Replaying those results sends no new requests to the model.

## Try a threshold change

In **Playground**, enter the following request.

> Has the money made it back to my card yet?

The expected tool is `check_refund`. At a write threshold of 0.22, the classifier proposes `issue_refund`. At 0.45, it abstains. The stricter setting prevents an incorrect write proposal and still leaves the customer's question unanswered.

Across Standard, moving from 0.22 to 0.45 drops incorrect write proposals from five to zero and reduces correct decisions from 61 to 50. The scores are uncalibrated. Treat these thresholds as experimental settings.

## Reproduce an intentional failure

From the repository root, with the Python environment active, run the regression fixture.

```sh
python -m tooltrial score examples/regression.jsonl --against data/reference.json
```

Expect **exit code 1** and case **tc013**. The fixture replaces a missed lookup with a proposed refund. Accuracy stays at 50/72. The new incorrect write triggers the failure.

## Save and inspect a comparison

With the Docker stack running, choose **Connected mode**, save a comparison and open it again from server history. Refresh the page, reconnect if needed and restore the saved comparison. The server stores the paired runs together and checks dataset fingerprints on submission.

## What the experiment measures

- Exact tool-name matching makes results reproducible. A correct tool name alone says nothing about its arguments, the caller's permissions or execution success.
- The hybrid simulation forwards only classifier abstentions. It leaves confident local mistakes in place. Its projected request savings come from replay.
- The separate Contrast set scores both members of a pair together. Classifier 0.45 got 18 of 32 individual requests right and completed only 4 of 16 pairs correctly.
- The datasets contain synthetic, single-turn English requests. The results describe these cases and configurations. Model size and inference method both vary across the LLM comparisons.

## Screenshot gallery

| Explore | Inspect |
| --- | --- |
| [Overview](images/overview.png) · [Standard comparison](images/standard-gpt-oss.png) | Six configurations and the selected comparison |
| [Challenge errors](images/challenge-errors.png) · [Case detail](images/negation-05.png) | The difference between a routing error and a regression |
| [Qwen regressions](images/qwen-regressions.png) · [Case tc018](images/qwen-case.png) | An incorrect read changes to an incorrect write proposal |
| [Performance](images/recorded-performance.png) · [Playground](images/playground.png) | Recorded LLM metrics and local classifier behavior |
| [Saved comparisons](images/saved-comparisons.png) · [Datasets](images/datasets.png) | Synthetic experiment history and expected tool names |
| [Mobile overview](images/overview-mobile.png) · [Light theme](images/overview-light.png) | Alternative layouts and appearance |

The [earlier 48-second demonstration](ToolTrial-demo.mp4) shows the original dashboard.
