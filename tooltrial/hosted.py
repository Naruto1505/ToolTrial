"""Explicit, single-turn, tool-selection experiments. Never dispatch a call."""

import argparse
import getpass
import hashlib
import json
import re
import sys
import time
import warnings
from contextlib import nullcontext
from datetime import UTC, datetime

import httpx

from .core import ROOT, Decision, Lab, regressions, summarize

URL = "https://api.groq.com/openai/v1/chat/completions"
MODEL = "openai/gpt-oss-120b"
SMOKE = ("tc013", "tc019", "tc065")
TOKEN_FIELDS = ("prompt_tokens", "completion_tokens", "total_tokens")
TOOL_NAME = re.compile(r"[A-Za-z0-9_-]{1,64}")
# Pin the reviewed synthetic inputs. Local edits must never silently go to Groq.
DIGESTS = {
    "standard": "00c8279f213031b9b2b5abaf99e0fe04214a2a752e75a40db74a68de291994b8",
    "challenge": "3697f641f22d6f77f1c544a656c5f8c63ab9a9f4fffcf7bbeeb3a7ad91394ad8",
}
SYSTEM = (
    "Route one synthetic customer support message. Choose at most one function. "
    "These functions identify intent only and need no arguments. "
    "Choose a write only for an explicit request for that change. "
    "For quoted actions, general questions, negations or unsupported requests, "
    "make no function call and respond with NO_TOOL. Never execute any action."
)


class HostedError(Exception):
    """Safe to display. Never include provider payloads or credentials."""


def payload(catalog, prompt):
    tools = [
        {
            "type": "function",
            "function": {
                "name": name,
                "description": f"{kind.upper()} - {description}",
                "parameters": {"type": "object", "properties": {}},
            },
        }
        for name, (kind, description) in catalog.items()
    ]
    return {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": prompt},
        ],
        "tools": tools,
        "tool_choice": "auto",
        "temperature": 0,
        "reasoning_effort": "low",
        "include_reasoning": False,
        "max_completion_tokens": 512,
        "stream": False,
    }


def parse_response(body, case_id):
    """Keep every proposed name, including duplicates and unknowns."""
    if (
        body["model"] != MODEL
        or not isinstance(body["choices"], list)
        or len(body["choices"]) != 1
    ):
        raise HostedError("Unexpected model or choice count.")
    choice = body["choices"][0]
    msg = choice["message"]
    if (
        msg["role"] != "assistant"
        or msg.get("refusal") is not None
        or msg.get("function_call") is not None
    ):
        raise HostedError("Unsupported response or refusal.")
    calls = msg.get("tool_calls")
    names = []
    if choice["finish_reason"] == "tool_calls" and isinstance(calls, list) and calls:
        for call in calls:
            name = call["function"]["name"]
            if call["type"] != "function" or not TOOL_NAME.fullmatch(name):
                raise HostedError("Malformed tool proposal.")
            names.append(name)
    elif not (
        choice["finish_reason"] == "stop"
        and (calls is None or calls == [])
        and isinstance(msg.get("content"), str)
        and msg["content"].strip() == "NO_TOOL"
    ):
        raise HostedError("Incomplete or ambiguous output. No decision recorded.")
    return Decision(id=case_id, calls=names)


def propose(client, key, catalog, case):
    started = time.monotonic()
    try:
        result = client.post(
            URL,
            headers={"Authorization": f"Bearer {key}"},
            json=payload(catalog, case.prompt),
            follow_redirects=False,
        )
    except httpx.HTTPError:
        raise HostedError(
            "Transport error. Request may have counted. No retry."
        ) from None
    if result.status_code != 200:
        advice = {
            401: "Check the API key.",
            403: "Check model access.",
            429: "Check your quota and wait before resuming.",
        }.get(result.status_code, "Check the model and provider settings.")
        raise HostedError(f"Groq HTTP {result.status_code}. {advice}")
    try:
        body = result.json()
        decision = parse_response(body, case.id)
        # Unknown tool names are normally retained, but never persist an echoed key.
        if key in "".join(decision.calls):
            raise HostedError("Unsafe provider output. No decision recorded.")
        usage = body.get("usage") or {}
        counts = {
            k: usage[k]
            for k in TOKEN_FIELDS
            if type(usage.get(k)) is int and usage[k] >= 0
        }
    except (ValueError, KeyError, TypeError, AttributeError, IndexError):
        raise HostedError("Invalid provider response. No decision recorded.") from None
    return {
        "decision": decision.model_dump(),
        "latency_ms": round((time.monotonic() - started) * 1000),
        "usage": counts,
        "utc": datetime.now(UTC).isoformat(),
    }


def plan(mode):
    suite = "challenge" if mode == "challenge" else "standard"
    lab = Lab(suite=suite)
    if lab.digest != DIGESTS[suite]:
        raise HostedError(
            "Synthetic dataset fingerprint changed. Check the source files."
        )
    cases = [lab.by_id[k] for k in SMOKE] if mode == "smoke" else lab.cases
    template = json.dumps(payload(lab.catalog, ""), sort_keys=True).encode()
    meta = {
        "version": 1,
        "provider": "groq",
        "model": MODEL,
        "mode": mode,
        "suite": suite,
        "dataset": lab.digest,
        "ids": [c.id for c in cases],
        "template_sha256": hashlib.sha256(template).hexdigest(),
    }
    return lab, cases, meta


def write_json(path, obj):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, indent=2) + "\n", encoding="utf8")
    tmp.replace(path)


def read_records(path, meta):
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf8"))
    if data["meta"] != meta:
        raise HostedError("Saved experiment does not match the current plan.")
    records = data["records"]
    if not isinstance(records, list):
        raise HostedError("Invalid checkpoint records.")
    ids = []
    for record in records:
        if not isinstance(record, dict) or set(record) != {
            "decision", "latency_ms", "usage", "utc"
        }:
            raise HostedError("Invalid checkpoint record.")
        decision = Decision.model_validate(record["decision"])
        if any(not TOOL_NAME.fullmatch(n) for n in decision.calls):
            raise HostedError("Invalid checkpoint tool name.")
        usage = record["usage"]
        if (
            type(record["latency_ms"]) is not int
            or record["latency_ms"] < 0
            or not isinstance(usage, dict)
            or any(k not in TOKEN_FIELDS or type(v) is not int or v < 0
                   for k, v in usage.items())
            or not isinstance(record["utc"], str)
            or datetime.fromisoformat(record["utc"]).isoformat() != record["utc"]
        ):
            raise HostedError("Invalid checkpoint metadata.")
        ids.append(decision.id)
    if ids != meta["ids"][: len(ids)]:
        raise HostedError("Invalid checkpoint order or duplicate case.")
    return records


def report(lab, cases, meta, records):
    decisions = [Decision.model_validate(r["decision"]) for r in records]
    if [d.id for d in decisions] != meta["ids"]:
        raise HostedError("Incomplete capture. No aggregate score.")
    if meta["mode"] == "smoke":
        rows = [lab.grade(c, d.calls) for c, d in zip(cases, decisions, strict=True)]
        return {"scope": "smoke only", "summary": summarize(rows), "rows": rows}
    graded = lab.score(decisions)
    baseline = lab.evaluate("ml", 0.45)
    graded["vs_classifier_045"] = {
        "regressions": regressions(baseline, graded),
        "correct_delta": graded["summary"]["correct"] - baseline["summary"]["correct"],
    }
    return graded


def secret():
    if not sys.stdin.isatty():
        raise HostedError("Use an interactive terminal for hidden key entry.")
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        key = getpass.getpass("Paste Groq API key (hidden), then press Enter: ").strip()
    if (
        not key
        or not key.isascii()
        or any(c.isspace() for c in key)
        or not key.isprintable()
    ):
        raise HostedError("Missing or invalid key format.")
    return key


def run(args, root, client, read_key=secret, pause=time.sleep):
    lab, cases, meta = plan(args.mode)
    folder = root / args.mode
    capture = folder / "capture.json"
    print(f"Groq | {MODEL} | {args.mode} | {len(cases)} synthetic cases")
    if not args.live and not args.replay:
        print("Offline preview. No API key or network used.")
        for case in cases:
            print(case.id, case.prompt.encode("ascii", "backslashreplace").decode())
        return
    records = read_records(capture, meta)
    if args.live:
        remaining = cases[len(records) :]
        if not remaining:
            raise HostedError(
                "Capture already complete. Use --replay for offline scoring."
            )
        print(f"Up to {len(remaining)} requests. Check your Free plan and quota first.")
        print("Sends routing instructions, synthetic messages and the tool catalog.")
        folder.mkdir(parents=True, exist_ok=True)
        key = read_key()
        for i, case in enumerate(remaining):
            if i:
                pause(12)
            print(f"Request {len(records) + 1}/{len(cases)} - {case.id}", flush=True)
            record = propose(client, key, lab.catalog, case)
            records.append(record)
            write_json(capture, {"meta": meta, "records": records})
    else:
        print("Offline replay. No requests sent.")
    result = report(lab, cases, meta, records)
    if args.live:
        write_json(folder / "report.json", {"meta": meta, **result})
        if args.mode != "smoke":
            text = "".join(json.dumps(r["decision"]) + "\n" for r in records)
            (folder / "decisions.jsonl").write_text(text, encoding="utf8")
    if args.mode == "smoke":
        for row in result["rows"]:
            print(
                row["id"],
                "expected",
                row["expected"],
                "| proposed",
                row["calls"] or "none",
            )
    print(json.dumps(result["summary"]))
    if "vs_classifier_045" in result:
        print("Against classifier 0.45", json.dumps(result["vs_classifier_045"]))
    print(f"Capture: local-results/hosted/{args.mode}/capture.json")


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument(
        "mode", choices=("smoke", "standard", "challenge"), nargs="?", default="smoke"
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--live", action="store_true", help="Send the remaining synthetic cases to Groq"
    )
    group.add_argument(
        "--replay", action="store_true", help="Regrade a complete local capture offline"
    )
    args = parser.parse_args()
    try:
        transport = httpx.Client(timeout=30, trust_env=False) if args.live else nullcontext()
        with transport as client:
            run(args, ROOT / "local-results" / "hosted", client)
    except HostedError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except (OSError, ValueError, TypeError, KeyError, EOFError, getpass.GetPassWarning):
        print(
            "Could not read input or save results. Check terminal and local files.",
            file=sys.stderr,
        )
        return 2
    except KeyboardInterrupt:
        print(
            "Stopped. Saved checkpoints remain. An unsaved request may have counted.",
            file=sys.stderr,
        )
        return 130
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
