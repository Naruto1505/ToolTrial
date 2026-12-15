"""Score the frozen contrast set with existing local routers. No network or writes."""

import argparse
import hashlib
import json
import re
from collections import defaultdict

from .core import DEFAULT, Lab, Row, features, read_rows, regressions, summarize

FROZEN = "3ca0488f63474d54e754317763890ab79a74dce77a5ae49cce10acdb2eb083a4"
GROUPS = ("destination", "quotation", "negation", "correction")
CONFIGS = (("search", 0.45), ("ml", 0.22), ("ml", 0.45))


def validate(cases, existing, catalog):
    """Reject duplicate inputs, split overlap, and pairs without a label change."""
    seen_ids = {r.id for r in existing}
    seen_prompts = {tuple(features(r.prompt)) for r in existing}
    pairs = defaultdict(dict)
    for r in cases:
        key = tuple(features(r.prompt))
        if r.id in seen_ids or key in seen_prompts:
            raise ValueError("Repeated ID or normalized prompt")
        seen_ids.add(r.id)
        seen_prompts.add(key)
        if r.expected != "none" and r.expected not in catalog:
            raise ValueError("Unknown gold label")
        group, _, suffix = r.id.partition("-")
        if group not in GROUPS or not re.fullmatch("0[1-4][ab]", suffix):
            raise ValueError("Unexpected pair ID")
        pairs[r.id[:-1]][r.id[-1]] = r.expected
    if len(pairs) != 16 or any(len(set(p.values())) != 2 for p in pairs.values()):
        raise ValueError("Require 16 complete pairs with distinct labels")


def load_cases(lab):
    path = DEFAULT / "contrast-v1.jsonl"
    # Ignore platform line endings but preserve the text and record order.
    data = path.read_text(encoding="utf-8-sig").encode("utf-8")
    if hashlib.sha256(data).hexdigest() != FROZEN:
        raise ValueError("Contrast v1 fingerprint mismatch")
    cases = [Row.model_validate_json(line) for line in data.splitlines()]
    existing = [
        r
        for name in ("train.jsonl", "cases.jsonl", "challenge.jsonl")
        for r in read_rows(DEFAULT / name, Row)
    ]
    validate(cases, existing, lab.catalog)
    return cases


def fallback_bound(rows):
    """Only abstentions reach the second stage. Kept proposals cannot be changed."""
    fixed_errors = [r["id"] for r in rows if r["calls"] and not r["ok"]]
    return {
        "escalated": sum(not r["calls"] for r in rows),
        "locked_error_ids": fixed_errors,
        "max_correct": len(rows) - len(fixed_errors),
        "min_wrong_writes": sum(r["wrong_write"] for r in rows),
    }


def metrics(rows):
    pairs = defaultdict(list)
    for row in rows:
        pairs[row["id"][:-1]].append(row)
    return {
        **summarize(rows),
        "pairs": len(pairs),
        "both_correct": sum(all(r["ok"] for r in pair) for pair in pairs.values()),
        "same_proposal": sum(
            pair[0]["calls"] == pair[1]["calls"] for pair in pairs.values()
        ),
        "missed_calls": sum(not r["calls"] and not r["ok"] for r in rows),
    }


def evaluate(lab, cases, method, threshold):
    ranks = lab.rank([r.prompt for r in cases])
    rows = [
        lab.grade(case, lab.route(rank, method, threshold))
        for case, rank in zip(cases, ranks, strict=True)
    ]
    return {
        "digest": FROZEN,
        "summary": metrics(rows),
        "groups": {
            g: metrics([r for r in rows if r["id"].startswith(g + "-")]) for g in GROUPS
        },
        "rows": rows,
    }


def benchmark():
    lab = Lab()
    cases = load_cases(lab)
    results = {
        "search" if method == "search" else f"ml-{t:.2f}": evaluate(
            lab, cases, method, t
        )
        for method, t in CONFIGS
    }
    return {
        "suite": "contrast-v1",
        "dataset_sha256": FROZEN,
        "standard_reference_digest": lab.digest,
        "results": results,
        "abstention_only_bound_045": fallback_bound(results["ml-0.45"]["rows"]),
        "regressions_022_to_045": regressions(results["ml-0.22"], results["ml-0.45"]),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--json", action="store_true", help="Print full case-level output"
    )
    args = parser.parse_args()
    result = benchmark()
    if args.json:
        print(json.dumps(result, ensure_ascii=True, indent=2))
        return
    print(
        "Contrast v1 | offline | correct cases | complete pairs | wrong writes | missed calls"
    )
    for name, run in result["results"].items():
        s = run["summary"]
        print(
            f"{name:12} {s['correct']}/{s['total']} cases | "
            f"{s['both_correct']}/{s['pairs']} pairs | "
            f"{s['wrong_writes']} wrong writes | {s['missed_calls']} missed calls"
        )
    bound = result["abstention_only_bound_045"]
    print(
        f"0.45 abstention-only fallback, theoretical limit: {bound['max_correct']} correct at most, "
        f"{bound['min_wrong_writes']} wrong writes at least. No hosted calls made."
    )
    print(
        "Regressions at 0.45 vs 0.22:",
        ", ".join(result["regressions_022_to_045"]) or "none",
    )


if __name__ == "__main__":
    main()
