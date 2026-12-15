"""Retrospective offline simulation. This policy is not an application router."""

import json

from .core import Decision, Lab, regressions
from .recorded import load_samples, metrics


def route(classifier, samples):
    """Only case IDs and proposals enter the choice of route."""
    recorded = {s.id: s for s in samples}
    decisions, used = [], []
    for proposal in classifier:
        if proposal.calls:
            decisions.append(proposal)
        else:
            sample = recorded[proposal.id]
            used.append(sample)
            decisions.append(Decision(id=sample.id, calls=sample.calls))
    return decisions, used


def simulate(lab):
    samples = load_samples(lab)
    classifier = [
        Decision(id=c.id, calls=lab.route(rank, "ml", 0.45))
        for c, rank in zip(lab.cases, lab.rank([c.prompt for c in lab.cases]), strict=True)
    ]
    decisions, used = route(classifier, samples)
    hybrid = lab.score(decisions)
    hosted = lab.score(samples)
    return {
        "hosted": hosted["summary"],
        "metrics": metrics(samples),
        "hybrid": hybrid["summary"],
        "requests": len(used),
        "estimated_tokens": sum(s.tokens for s in used),
        "request_reduction": 1 - len(used) / len(samples),
        "regressions": regressions(hosted, hybrid),
    }


def main():
    results = {suite: simulate(Lab(suite=suite)) for suite in ("standard", "challenge")}
    combined = {
        key: sum(r["hybrid"][key] for r in results.values())
        for key in ("total", "correct", "wrong_writes", "abstained")
    }
    for key in ("requests", "estimated_tokens"):
        combined[key] = sum(r[key] for r in results.values())
    combined["accuracy"] = combined["correct"] / combined["total"]
    combined["request_reduction"] = 1 - combined["requests"] / combined["total"]
    combined["regressions"] = [i for r in results.values() for i in r["regressions"]]
    print(json.dumps({"retrospective_simulation": results, "combined": combined}, indent=2))


if __name__ == "__main__":
    main()
