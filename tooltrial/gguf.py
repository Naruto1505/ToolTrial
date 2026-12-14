"""Optional, CPU-only Qwen2.5 constrained router. Emits labels, never invokes tools."""

import argparse
import hashlib
import json
from pathlib import Path
from time import perf_counter

from .core import DEFAULT, Decision, Lab, Row, read_rows

SYSTEM = """Choose one support tool for the user's final request.
Return exactly its name. Return none for general questions, unrelated requests, or if no action is needed.
Only choose a write tool if the customer explicitly asks for a change. A question about an existing transaction is a lookup.
Available tools:
"""


def make_prompt(catalog, request, examples=""):
    descriptions = "\n".join(
        f"{name} ({effect}): {desc}" for name, (effect, desc) in catalog.items()
    )
    return (
        f"<|im_start|>system\n{SYSTEM}{descriptions}<|im_end|>\n"
        + examples
        + f"<|im_start|>user\n{request}<|im_end|>\n<|im_start|>assistant\n"
    )


def training_shots():
    seen = {}
    for row in read_rows(DEFAULT / "train.jsonl", Row):
        seen.setdefault(row.expected, row.prompt)
    return "".join(
        f"<|im_start|>user\n{request}<|im_end|>\n<|im_start|>assistant\n{name}<|im_end|>\n"
        for name, request in seen.items()
    )


def benchmark(path, directory, suites, threads, few_shot=False):
    examples = training_shots() if few_shot else ""
    mode = "qwen-few" if few_shot else "qwen"
    from llama_cpp import Llama, LlamaGrammar, __version__

    directory.mkdir(exist_ok=True, parents=True)
    with path.open("rb") as f:
        sha = hashlib.file_digest(f, "sha256").hexdigest()
    model = Llama(
        model_path=str(path),
        seed=42,
        n_ctx=2048,
        n_threads=threads,
        n_gpu_layers=0,
        verbose=False,
    )
    for suite in suites:
        lab = Lab(suite=suite)
        names = [*lab.catalog, "none"]
        grammar = LlamaGrammar.from_string(
            "root ::= " + " | ".join(json.dumps(n) for n in names), verbose=False
        )
        results = []
        samples = []
        start = perf_counter()
        for case in lab.cases:
            prompt = make_prompt(lab.catalog, case.prompt, examples)
            answer = model(
                prompt,
                temperature=0,
                max_tokens=24,
                grammar=grammar,
                stop=["<|im_end|>"],
            )
            label = answer["choices"][0]["text"].strip()
            if label not in names:
                raise ValueError(f"Unexpected output on {case.id}: {label!r}")
            results.append(
                Decision(id=case.id, calls=[] if label == "none" else [label])
            )
            samples.append({"id": case.id, "output": label, **answer["usage"]})
        elapsed = perf_counter() - start
        score = lab.score(results)
        print(suite, score["summary"], round(elapsed, 2), flush=True)
        base = directory / f"{mode}-{suite}"
        metadata = {
            "model": model.metadata.get("general.name"),
            "sha256": sha,
            "llama_cpp_python": __version__,
            "dataset": lab.digest,
            "seconds": round(elapsed, 3),
            "threads": threads,
            "temperature": 0,
            "seed": 42,
            "grammar_labels": names,
            "prompt_template": make_prompt(lab.catalog, "{request}", examples),
            "summary": score["summary"],
            "samples": samples,
        }
        base.with_suffix(".json").write_text(
            json.dumps(metadata, indent=2) + "\n", encoding="utf8"
        )
        base.with_suffix(".jsonl").write_text(
            "".join(r.model_dump_json() + "\n" for r in results), encoding="utf8"
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("model", type=Path)
    p.add_argument("--out", type=Path, default=Path("local-results"))
    p.add_argument("--threads", type=int, default=4)
    p.add_argument("--few-shot", action="store_true")
    args = p.parse_args()
    benchmark(
        args.model, args.out, ["standard", "challenge"], args.threads, args.few_shot
    )
