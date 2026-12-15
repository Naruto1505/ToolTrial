import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from tooltrial import hosted, hybrid, recorded
from tooltrial.core import ROOT, Lab, regressions


class RecordedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.labs = {s: Lab(suite=s) for s in ("standard", "challenge")}

    def test_provenance_and_grades(self):
        manifest = json.loads((ROOT / "evidence/gpt-oss-120b.json").read_bytes())
        for suite, lab in self.labs.items():
            _, _, plan = hosted.plan(suite)
            self.assertEqual(plan["template_sha256"], manifest["template_sha256"])
            template = hosted.payload(lab.catalog, "")
            for key, value in manifest["generation"].items():
                self.assertEqual(template[key], value)
            report = lab.score(recorded.load_samples(lab))
            standard = suite == "standard"
            stats = report["summary"]
            self.assertEqual(stats["correct"], 72 if standard else 31)
            self.assertEqual(stats["abstained"], 12)
            self.assertEqual(stats["wrong_writes"], 0)
            self.assertEqual(stats["unknown"], 0)
            self.assertEqual(regressions(lab.evaluate("ml", .45), report), [])
            misses = [(r["id"], r["expected"], r["calls"]) for r in report["rows"] if not r["ok"]]
            self.assertEqual(misses, [] if standard else [
                ("negation-05", "get_address", ["track_order"])
            ])

    def test_invalid_evidence(self):
        lab = self.labs["standard"]
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        name = "gpt-oss-120b.json"
        file = "gpt-oss-120b-standard.jsonl"
        manifest = json.loads((ROOT / "evidence" / name).read_bytes())
        rows = [json.loads(x) for x in (ROOT / "evidence" / file).read_bytes().splitlines()]

        def reject(data, **overrides):
            info = dict(manifest["suites"]["standard"])
            raw = b"\n".join(json.dumps(r).encode() for r in data)
            info["sha256"] = hashlib.sha256(raw).hexdigest()
            meta = dict(manifest, suites={"standard": info})
            (folder / name).write_text(json.dumps(meta | overrides))
            (folder / file).write_bytes(raw)
            with self.assertRaises(ValueError):
                recorded.load_samples(lab, folder)

        for key in ("provider", "model", "method", "template_sha256"):
            reject(rows, **{key: "invalid"})
        reject(rows, suites={"standard": {"dataset": "invalid"}})
        reject(rows[:-1])
        reject([{k: v for k, v in rows[0].items() if k != "calls"}, *rows[1:]])
        reject([rows[1], *rows[1:]])
        for change in ({"calls": ["invented"]}, {"calls": None},
                       {"latency_ms": -1}, {"input_tokens": 1.5}):
            reject([rows[0] | change, *rows[1:]])

    def test_statistics_and_simulation(self):
        for suite, counts, expected in [
            ("standard", (34289, 2368, 36657, 312, 1265), (71, 32, 0, 16222, 11, 1)),
            ("challenge", (15341, 1009, 16350, 492.5, 875), (25, 18, 1, 9227, 7, 6)),
        ]:
            data = hybrid.simulate(self.labs[suite])
            m = data["metrics"]
            self.assertEqual((m["input_tokens"], m["completion_tokens"], m["total_tokens"],
                              m["median_ms"], m["p95_ms"]), counts)
            h = data["hybrid"]
            self.assertEqual((h["correct"], data["requests"], h["wrong_writes"],
                              data["estimated_tokens"], h["abstained"],
                              len(data["regressions"])), expected)
