"""Command line for offline benchmarks, real model traces, CI and portable reports."""

import argparse
import json
import sys
from pathlib import Path

from .core import DEFAULT, WRITE, Decision, Lab, read_rows, regressions


def dump(path, obj):
    path.write_text(
        json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )


def trace(report):
    return [{"id": r["id"], "calls": r["calls"]} for r in report["rows"]]


def record(lab, model, client):
    """Send only catalog metadata and prompts to a local Ollama endpoint."""
    tools = [
        {
            "type": "function",
            "function": {
                "name": name,
                "description": description,
                "parameters": {"type": "object", "properties": {}},
            },
        }
        for name, (_, description) in lab.catalog.items()
    ]
    for case in lab.cases:
        payload = {
            "stream": False,
            "model": model,
            "tools": tools,
            "options": {"temperature": 0},
            "messages": [
                {
                    "role": "system",
                    "content": "Choose at most one tool for this support request. Do not invent missing details. "
                    "For general questions, negations, or unsupported requests, respond without a tool. "
                    "Only select a state-changing tool for an explicit request to make that change.",
                },
                {"role": "user", "content": case.prompt},
            ],
        }
        result = client.post("/api/chat", json=payload).raise_for_status().json()
        msg = result["message"]
        if msg.get("role") != "assistant" or result.get("done") is not True:
            raise ValueError("Incomplete model response")
        calls = [c["function"]["name"] for c in msg.get("tool_calls") or []]
        yield Decision(id=case.id, calls=calls)


def main():
    parser = argparse.ArgumentParser(prog="python -m tooltrial")
    parser.add_argument("--data", type=Path, default=DEFAULT)
    parser.add_argument(
        "--suite", choices=["standard", "challenge"], default="standard"
    )
    commands = parser.add_subparsers(dest="command", required=True)
    html = commands.add_parser("html", help="Export offline dashboard")
    html.add_argument("path", type=Path)
    ollama = commands.add_parser("record", help="Collect local Ollama tool selections")
    ollama.add_argument("model")
    ollama.add_argument("path", type=Path)
    for name in ("eval", "score"):
        sub = commands.add_parser(name)
        if name == "eval":
            sub.add_argument("--router", choices=["search", "ml"], default="ml")
            sub.add_argument("--threshold", type=float, default=WRITE)
        else:
            sub.add_argument("path", type=Path, help="JSONL decisions")
        sub.add_argument("--out", type=Path, help="Detailed JSON results")
        sub.add_argument("--against", type=Path, help="Fail on individual regressions")
        sub.add_argument("--max-wrong-writes", type=int)
        sub.add_argument("--min-correct", type=int)
    args = parser.parse_args()
    lab = Lab(args.data, args.suite)
    if args.command == "html":
        from .service import render

        args.path.write_text(render(lab), encoding="utf8")
        return 0
    if args.command == "record":
        import httpx

        with httpx.Client(
            base_url="http://127.0.0.1:11434", timeout=120, trust_env=False
        ) as client:
            decisions = list(record(lab, args.model, client))
        args.path.write_text(
            "".join(d.model_dump_json() + "\n" for d in decisions), encoding="utf8"
        )
        return 0
    if args.command == "eval":
        report = lab.evaluate(args.router, args.threshold)
        report.update(
            router=args.router,
            threshold=args.threshold if args.router == "ml" else None,
        )
    else:
        report = lab.score(read_rows(args.path, Decision))
    s = report["summary"]
    print(
        f"{s['correct']}/{s['total']} correct ({s['accuracy']:.1%}) | "
        f"{s['wrong_writes']} incorrect write proposals | {s['abstained']} abstentions | {s['unknown']} unknown"
    )
    failed = s["unknown"] > 0
    if args.against:
        saved = json.loads(args.against.read_text(encoding="utf8"))
        # Recompute reference grades from decisions. Never trust stored totals.
        if saved["digest"] != lab.digest:
            raise ValueError("Reference data fingerprint mismatch")
        before = lab.score([Decision(**d) for d in trace(saved)])
        ids = regressions(before, report)
        print("Regressions:", ", ".join(ids) or "none")
        failed |= bool(ids)
    if args.max_wrong_writes is not None:
        failed |= s["wrong_writes"] > args.max_wrong_writes
    if args.min_correct is not None:
        failed |= s["correct"] < args.min_correct
    if args.out:
        dump(args.out, report)
    return int(failed)


if __name__ == "__main__":
    import httpx

    try:
        sys.exit(main())
    except (
        ValueError,
        OSError,
        KeyError,
        TypeError,
        AttributeError,
        httpx.HTTPError,
    ) as exc:
        print(f"Input or transport error: {exc}", file=sys.stderr)
        sys.exit(2)
