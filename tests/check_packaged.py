"""Offline release gates for the checkout or stdin in the production image."""

import json
import subprocess
import sys
from unittest.mock import patch

from tooltrial.core import ROOT
from tooltrial.runs import engine, replay


def command(*args, expected=0):
    result = subprocess.run(
        [sys.executable, "-m", *args], capture_output=True, text=True, timeout=90
    )
    if result.returncode != expected:
        raise RuntimeError(f"{args} exited {result.returncode}: {result.stderr}")
    return result.stdout


def check():
    if not __debug__:
        raise RuntimeError("Checks require Python assertions")
    reference = ("--against", "data/reference.json")
    print(command("tooltrial", "eval", "--threshold", "0.45", *reference,
                  "--max-wrong-writes", "0", "--min-correct", "50"))
    broken = command("tooltrial", "score", "examples/regression.jsonl", *reference, expected=1)
    assert broken.splitlines()[-1] == "Regressions: tc013", broken
    print("Intentional exit 1:", broken.strip())
    print(command("tooltrial", "--suite", "challenge", "eval"))
    for suite, expected in [
        ("standard", [(50, 0), (20, 33), (39, 13), (72, 0)]),
        ("challenge", [(14, 1), (7, 18), (13, 14), (31, 0)]),
    ]:
        lab = engine(suite)
        with patch("socket.socket.connect", side_effect=AssertionError("network")):
            results = [lab.evaluate("ml", 0.45)]
            results.extend(replay(lab, name) for name in ("qwen", "qwen-few", "gpt-oss-120b"))
        actual = [(r["summary"]["correct"], r["summary"]["wrong_writes"]) for r in results]
        assert actual == expected, actual
        print(suite, "classifier, Qwen 0/11, GPT-OSS (correct, wrong writes)", actual)

    hybrid = json.loads(command("tooltrial.hybrid"))["combined"]
    assert (hybrid["correct"], hybrid["total"], hybrid["requests"],
            hybrid["wrong_writes"]) == (96, 104, 50, 1)
    print("Hybrid", hybrid)
    contrast = json.loads(command("tooltrial.contrast", "--json"))
    assert contrast["dataset_sha256"] == (
        "3ca0488f63474d54e754317763890ab79a74dce77a5ae49cce10acdb2eb083a4"
    )
    summary = contrast["results"]["ml-0.45"]["summary"]
    assert (summary["correct"], summary["both_correct"], summary["wrong_writes"]) == (18, 4, 8)
    print("Contrast", contrast["dataset_sha256"], summary)
    assert (ROOT / "ToolTrial.html").is_file()


if __name__ == "__main__":
    check()
