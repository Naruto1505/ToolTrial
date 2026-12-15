"""Read the reviewed GPT-OSS samples. No provider client is required."""

import hashlib
import json
from math import ceil
from statistics import mean, median

from pydantic import ConfigDict, Field

from .core import ROOT, Decision

ROUTER = "gpt-oss-120b"
TEMPLATE = "f0be4efa81db0afeef9640e363fe3731477a555a1ff4a2836b0799f12bf8e7ed"


class Sample(Decision):
    model_config = ConfigDict(strict=True, extra="forbid")
    input_tokens: int = Field(gt=0)
    completion_tokens: int = Field(ge=0)
    latency_ms: int = Field(gt=0)

    @property
    def tokens(self):
        return self.input_tokens + self.completion_tokens


def load_samples(lab, folder=ROOT / "evidence"):
    manifest = json.loads((folder / f"{ROUTER}.json").read_bytes())
    info = manifest["suites"][lab.suite]
    if (
        manifest["provider"] != "groq"
        or manifest["model"] != "openai/gpt-oss-120b"
        or manifest["method"] != "Native function calling"
        or manifest["template_sha256"] != TEMPLATE
        or info["dataset"] != lab.digest
    ):
        raise ValueError("Recorded model or benchmark mismatch")
    raw = (folder / f"{ROUTER}-{lab.suite}.jsonl").read_bytes()
    if hashlib.sha256(raw).hexdigest() != info["sha256"]:
        raise ValueError("Recorded sample fingerprint mismatch")
    samples = [Sample.model_validate_json(line) for line in raw.splitlines()]
    if [s.id for s in samples] != [c.id for c in lab.cases]:
        raise ValueError("Expected each benchmark ID once in suite order")
    for s in samples:
        if len(s.calls) > 1 or any(name not in lab.catalog for name in s.calls):
            raise ValueError("Unsupported recorded proposal")
    return samples


def metrics(samples):
    times = sorted(s.latency_ms for s in samples)
    total = sum(s.tokens for s in samples)
    return {
        "requests": len(samples),
        "input_tokens": sum(s.input_tokens for s in samples),
        "completion_tokens": sum(s.completion_tokens for s in samples),
        "total_tokens": total,
        "average_tokens": total / len(samples),
        "mean_ms": mean(times),
        "median_ms": median(times),
        "p95_ms": times[ceil(0.95 * len(times)) - 1],
    }
