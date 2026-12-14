# Demo and interview guide

## First show the model comparison

From the server dashboard, save both Qwen runs on the standard suite. Compare them and explain the four newly incorrect write proposals. Then choose Challenge, ML at 0.45 and Wrong writes. The customer wanted a translation, yet the model chose open_ticket. This is a more informative failure than an average score.

## A 90-second classifier walkthrough

1. Open ToolTrial.html and read the default prompt aloud. A customer wants to know whether a refund arrived. Show the difference between checking the refund and issuing another one.
2. Move the write threshold to 0.22 and filter for **Wrong writes**. Point out the five mistakes and 84.7% overall accuracy. Select the negated plan change.
3. Return to 0.45. The five wrong write proposals disappear. Select **Correct calls lost** to show what the stricter rule costs. An abstention still counts as a miss when the customer needed a lookup.
4. Run the command below. The fixture replaces a missed lookup with a proposed refund. Both outcomes are wrong, so overall accuracy stays at 50/72. The case-level check flags tc013 and exits with code 1.

```sh
python -m tooltrial score examples/regression.jsonl --against data/reference.json
```

## Questions worth preparing for

**Why use a small classifier?** It is cheap to rerun and gives a repeatable baseline. The scorer accepts independent decisions from an LLM or a production router, so a team can compare them under the same rules. The classifier itself has limited ability to interpret intent and negation.

**Why compare individual cases?** Aggregate improvements can hide a new damaging error. The same accuracy can also conceal different consequences. The gate tracks lost correct decisions and new wrong writes independently.

**Why does 0.45 work?** It is an illustrative threshold on a synthetic dataset. Scores are uncalibrated. For deployment, define the cost of errors, calibrate and tune on validation data, then evaluate once on independent cases. Requests from the same customer or paraphrase family should stay in the same split.

**What would you change for production?** Add argument and authorization checks at execution time, require confirmation for consequential actions and test multi-step outcomes. Review false refusals alongside risky proposals. Track the model, prompt, tool catalog and data version for every run.

**How can I make this project my own?** Write a separate challenge set before changing the code. Add twenty further requests in your own words, especially mixed intents, negations, misspellings and ambiguous follow-ups. Define expected outcomes first. Record the first run and explain at least two failures. Never include employer data. Keep any new evaluation separate from the original results.

## Résumé wording after reproducing the demo

Built a Python evaluation suite with FastAPI, MCP, PostgreSQL and OpenTelemetry. Evaluated 208 Qwen tool-selection decisions across 104 synthetic cases and identified four newly incorrect write proposals despite a gain of 19 correct decisions on the standard suite.

## Publishing checklist

- Run the tests and the intentional failure locally. Read the scorer, explain the threshold tradeoff and make a change you can defend.
- Use a public repository only after reviewing the files. Include the workflow directory and the portable HTML. Do not include the virtual environment, credentials or private traces.
- Record a short walkthrough of the identical-accuracy regression. Link the repository and demo from the résumé after they are available.
- Describe the tests as synthetic. Avoid claims about live LLM performance, users, money saved or production safety.
