import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from tooltrial import runs
from tooltrial.core import DEFAULT, Row, read_rows
from tooltrial.gguf import training_shots
from tooltrial.history import History
from tooltrial.service import app
from tooltrial.telemetry import make_tracer


class Evidence(unittest.TestCase):
    def test_splits(self):
        a, b = runs.engine("standard"), runs.engine("challenge")
        self.assertEqual(len(b.cases), 32)
        self.assertFalse(a.by_id.keys() & b.by_id.keys())
        self.assertNotEqual(a.digest, b.digest)
        self.assertTrue((a.model.coef_ == b.model.coef_).all())
        self.assertEqual(b.evaluate()["summary"]["wrong_writes"], 1)
        self.assertEqual(b.evaluate()["summary"]["correct"], 14)

    def test_prompt_examples(self):
        shots = training_shots()
        self.assertEqual(shots.count("<|im_start|>user"), 11)
        for file in ("challenge.jsonl", "cases.jsonl"):
            for case in read_rows(DEFAULT / file, Row):
                self.assertNotIn(case.prompt, shots)

    def test_recordings(self):
        for suite, counts in [
            ("standard", [(20, 33), (39, 13)]),
            ("challenge", [(7, 18), (13, 14)]),
        ]:
            for method, pair in zip(["qwen", "qwen-few"], counts, strict=True):
                report = runs.replay(runs.engine(suite), method)
                self.assertEqual(
                    (report["summary"]["correct"], report["summary"]["wrong_writes"]),
                    pair,
                )

    def test_replay_fingerprint(self):
        with (
            patch.object(runs.engine("standard"), "digest", "changed"),
            self.assertRaises(ValueError),
        ):
            runs.replay(runs.engine("standard"), "qwen")


class RunAPI(unittest.TestCase):
    def setUp(self):
        temp = self.enterContext(tempfile.TemporaryDirectory())
        self.db = Path(temp) / "test.sqlite"
        self.spans = Path(temp) / "events.jsonl"
        self.enterContext(patch.object(runs, "history", History(url="", path=self.db)))
        self.enterContext(patch.object(runs, "tracer", make_tracer(self.spans)))
        self.client = self.enterContext(TestClient(app))

    def save(self, **options):
        resp = self.client.post("/runs", json=options)
        self.assertEqual(resp.status_code, 201)
        return resp.json()

    def compare(self, x, y):
        return self.client.get(
            "/runs/compare", params={"before": x["id"], "after": y["id"]}
        )

    def test_history_reopen_and_compare(self):
        a, b = self.save(), self.save(threshold=0.22)
        self.assertEqual(
            History(url="", path=self.db).get(a["id"])["summary"]["correct"], 50
        )
        self.assertEqual(self.client.get("/runs").json()["runs"][0]["id"], b["id"])
        self.assertEqual(
            self.client.get("/runs/" + b["id"]).json()["summary"]["correct"], 61
        )
        self.assertEqual(len(self.compare(a, b).json()["new_wrong_writes"]), 5)

    def test_mismatch(self):
        self.assertEqual(
            self.compare(self.save(), self.save(suite="challenge")).status_code, 409
        )

    def test_invalid_inputs(self):
        for obj in [
            {"suite": "other"},
            {"router": "untrusted"},
            {"threshold": 0.01},
            {"path": "./abc"},
        ]:
            self.assertEqual(self.client.post("/runs", json=obj).status_code, 422)
        self.assertEqual(self.client.get("/runs/missing").status_code, 404)
        self.assertEqual(self.client.get("/runs?limit=300").status_code, 422)
        self.assertEqual(self.client.get("/runs").json()["runs"], [])

    def test_instrumentation(self):
        run = self.save(router="qwen-few")
        self.assertEqual(run["summary"]["correct"], 39)
        data = self.spans.read_text()
        self.assertNotIn("prompt", data)
        self.assertNotIn("postgresql://", data)
        records = [json.loads(x) for x in data.splitlines()]
        self.assertEqual({s["trace_id"] for s in records}, {run["trace_id"]})
        self.assertEqual(
            [s["name"] for s in records],
            ["tooltrial.score", "tooltrial.persist", "tooltrial.run"],
        )
        self.assertTrue(all(s["parent"] == records[-1]["span_id"] for s in records[:2]))

    @unittest.skipUnless(
        os.getenv("TOOLTRIAL_TEST_DATABASE_URL"),
        "Requires dedicated PostgreSQL test database",
    )
    def test_postgres(self):
        url = os.environ["TOOLTRIAL_TEST_DATABASE_URL"]
        with patch.object(runs, "history", History(url=url)):
            a = self.save(suite="challenge", router="qwen")
            b = self.save(suite="challenge", router="qwen-few")
            self.assertEqual(self.client.get("/runs").json()["backend"], "postgresql")
            self.assertEqual(self.compare(a, b).json()["correct_delta"], 6)
            self.assertEqual(
                History(url=url).get(b["id"])["summary"]["wrong_writes"], 14
            )
