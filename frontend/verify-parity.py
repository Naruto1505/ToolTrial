"""Run from frontend using the ToolTrial virtual environment after npm ci."""
import json
from pathlib import Path
import shutil
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from tooltrial.core import Lab  # noqa: E402


def main():
    node = shutil.which("node")
    if not node:
        raise SystemExit("Node is required.")
    here = root / "frontend"
    subprocess.run([node, "prepare-data.mjs"], check=True, cwd=here)
    result = subprocess.run(
        [node, "parity.mjs"], cwd=here, stdout=subprocess.PIPE, check=True
    )
    actual = json.loads(result.stdout)
    count = 0
    for suite in ["standard", "challenge"]:
        lab = Lab(suite=suite)
        ranks = list(lab.rank([r.prompt for r in lab.cases]))
        for i in range(22, 101):
            expected = [(lab.route(q, "ml", i / 100) or ["none"])[0] for q in ranks]
            if actual[suite][i - 22] != expected:
                raise SystemExit(f"Mismatch in {suite} at {i / 100}")
            count += len(expected)
    print(f"Matched {count} TypeScript and Python decisions.")


if __name__ == "__main__":
    main()
