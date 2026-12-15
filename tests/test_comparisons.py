import json
import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient

from tooltrial import runs
from tooltrial.history import History
from tooltrial.service import app
from tooltrial.telemetry import make_tracer


class Comparisons(unittest.TestCase):
    def setUp(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path = folder / "history.sqlite"
        self.spans = folder / "spans.jsonl"
        self.db = History(url="", path=self.path)
        self.enterContext(patch.object(runs, "history", self.db))
        self.enterContext(patch.object(runs, "tracer", make_tracer(self.spans)))
        self.client = self.enterContext(TestClient(app))
        self.config = dict(suite="standard", digest=runs.engine("standard").digest,
                           before="qwen", after="qwen-few", threshold=0.45)
        self.body = dict(self.config, id=uuid4().hex)

    def test_capabilities_and_preview(self):
        info = self.client.get("/capabilities").json()
        self.assertEqual(info["backend"], "sqlite")
        self.assertEqual(set(info["routers"]), {"ml", "search", "qwen", "qwen-few", "gpt-oss-120b"})
        self.assertEqual(set(info["suites"]), {"standard", "challenge"})
        for suite, digest in info["suites"].items():
            response = self.client.post("/comparisons/preview", json={
                **self.config, "suite": suite, "digest": digest})
            result = response.json()
            self.assertEqual(result["changes"]["correct_delta"], 19 if suite == "standard" else 6)
            if suite == "standard":
                self.assertEqual([len(result["changes"][k]) for k in
                                  ("fixed", "regressions", "new_wrong_writes")], [23, 5, 4])
                self.assertEqual([result["chart"][k]["correct"] for k in
                                  ("search", "base", "ml", "qwen", "qwen-few")],
                                 [38, 61, 50, 20, 39])
        self.assertFalse(self.path.exists())

    def test_invalid(self):
        for change, status in [
            (dict(suite="challenge"), 409), (dict(before="qwen-few"), 422),
            (dict(after="other"), 422), (dict(threshold=45), 422),
            (dict(threshold=0.455), 422), (dict(prompt="private"), 422),
        ]:
            response = self.client.post("/comparisons", json=self.body | change)
            self.assertEqual(response.status_code, status)
        self.assertEqual(self.client.get("/comparisons/missing").status_code, 404)
        self.assertEqual(self.db.list(), [])

    def test_atomic_rollback(self):
        insert = self.db._insert

        def fail_second(*args):
            if args[3] == "qwen-few":
                raise RuntimeError("failed second insert")
            return insert(*args)

        with patch.object(self.db, "_insert", side_effect=fail_second):
            with self.assertRaises(RuntimeError):
                self.client.post("/comparisons", json=self.body)
        self.assertEqual(self.db.list(), [])
        self.assertEqual(self.db.pairs(), [])

    def test_restore_retry_and_tracing(self):
        self.client.post("/predict", json={"prompt": "private playground input"})
        saved = self.client.post("/comparisons", json=self.body).json()
        spans = [json.loads(line) for line in self.spans.read_text().splitlines()]
        self.assertNotIn("private playground", self.spans.read_text())
        self.assertEqual({s["trace_id"] for s in spans}, {saved["trace_id"]})
        self.assertEqual(spans[-1]["attributes"]["tooltrial.baseline_id"], saved["baseline"])
        self.assertIn("tooltrial.persist", {s["name"] for s in spans})
        with patch.object(runs, "history", History(url="", path=self.path)):
            self.assertEqual(self.client.get("/comparisons/" + saved["id"]).json(), saved)
            self.assertEqual(self.client.post("/comparisons", json=self.body).json(), saved)
            self.assertEqual(self.client.post("/comparisons", json=self.body | {"before": "ml"}).status_code, 409)
            self.assertEqual(len(self.client.get("/comparisons").json()), 1)
            self.assertEqual(len(self.client.get("/runs").json()["runs"]), 2)
            self.assertEqual(self.db.compare(saved["baseline"], saved["candidate"]), saved["changes"])

    def test_all_method_pairs_and_suites(self):
        for suite in ("standard", "challenge"):
            lab = runs.engine(suite)
            reports = {
                "base": lab.evaluate("ml", 0.22),
                "ml": lab.evaluate("ml", 0.67),
                "search": lab.evaluate("search"),
                "qwen": runs.replay(lab, "qwen"),
                "qwen-few": runs.replay(lab, "qwen-few"),
                "gpt-oss-120b": runs.replay(lab, "gpt-oss-120b"),
            }
            for before, a in reports.items():
                for after, b in reports.items():
                    if before == after:
                        continue
                    data = dict(suite=suite, digest=lab.digest, threshold=0.67,
                                before=before, after=after)
                    result = self.client.post("/comparisons/preview", json=data).json()
                    self.assertEqual(result["a"], a)
                    self.assertEqual(result["b"], b)
                    self.assertEqual(result["changes"], self.db.changes(a, b))
        self.assertFalse(self.path.exists())

    def test_concurrent_same_key(self):
        def submit(_):
            return self.client.post("/comparisons", json=self.body).json()

        with ThreadPoolExecutor(max_workers=2) as pool:
            first, second = pool.map(submit, range(2))
        self.assertEqual(first, second)
        self.assertEqual(len(self.db.pairs()), 1)
        self.assertEqual(len(self.db.list()), 2)

    def test_thresholds(self):
        body = dict(self.body, before="base", after="ml", threshold=0.73)
        result = self.client.post("/comparisons", json=body).json()
        self.assertEqual(result["b"], runs.engine("standard").evaluate("ml", 0.73))
        self.assertEqual(sorted(r["threshold"] for r in self.db.list()), [0.22, 0.73])

    def test_recorded_runs_and_reopen(self):
        with patch("httpx.HTTPTransport.handle_request", side_effect=AssertionError):
            for suite, correct in (("standard", 72), ("challenge", 31)):
                params = {"suite": suite, "router": "gpt-oss-120b"}
                report = self.client.get("/evaluate", params=params).json()
                self.assertEqual(report["summary"]["correct"], correct)
                single = self.client.post("/runs", json=params).json()
                self.assertEqual(self.client.get("/runs/" + single["id"]).json(), report)
                body = dict(self.body, suite=suite, before="ml", after=params["router"],
                            digest=report["digest"], id=uuid4().hex)
                pair = self.client.post("/comparisons", json=body).json()
                self.assertEqual(pair["b"], report)
                with patch.object(runs, "history", History(url="", path=self.path)):
                    restored = self.client.get("/comparisons/" + pair["id"]).json()
                    self.assertEqual(restored, pair)
                    changes = self.client.get("/runs/compare", params={
                        "before": pair["baseline"], "after": pair["candidate"]
                    }).json()
                    self.assertEqual(changes, pair["changes"])

    def test_five_bar_history_remains_immutable(self):
        pair = self.client.post("/comparisons", json=self.body).json()
        chart = dict(pair["chart"])
        del chart["gpt-oss-120b"]
        with self.db.connect() as execute:
            execute("UPDATE tooltrial_comparisons SET chart=? WHERE id=?",
                    (json.dumps(chart), pair["id"]))
        self.assertEqual(self.client.get("/comparisons/" + pair["id"]).json(), pair)
        self.assertEqual(self.db.pairs(pair["id"])[0]["chart"], chart)

    def test_production_api_paths(self):
        self.assertEqual(self.client.get("/api/capabilities").json(),
                         self.client.get("/capabilities").json())
        request = {"prompt": "Where is my refund?"}
        self.assertEqual(self.client.post("/api/predict", json=request).json(),
                         self.client.post("/predict", json=request).json())
        self.assertEqual(self.client.get("/api/unknown").status_code, 404)
        self.assertEqual(self.client.get("/ToolTrial.html").status_code, 200)

    @unittest.skipUnless(os.getenv("TOOLTRIAL_TEST_DATABASE_URL"),
                         "Requires dedicated PostgreSQL test database")
    def test_postgres_comparison_transactions(self):
        db = History(url=os.environ["TOOLTRIAL_TEST_DATABASE_URL"])
        self.enterContext(patch.object(runs, "history", db))
        path = "/api/comparisons"
        body = dict(self.body, before="ml", after="gpt-oss-120b")
        key = body["id"]
        original = db._insert
        attempted = []

        def fail_second(execute, run_id, *args):
            attempted.append(run_id)
            if len(attempted) == 2:
                raise RuntimeError("Injected second insert failure")
            return original(execute, run_id, *args)

        with patch.object(db, "_insert", fail_second), self.assertRaisesRegex(
            RuntimeError, "Injected second"
        ):
            self.client.post(path, json=body)
        self.assertEqual(len(attempted), 2)
        self.assertEqual(db.pairs(key), [])
        with self.assertRaises(KeyError):
            db.get(attempted[0])

        with db.connect() as execute:
            count = execute("SELECT count(*) FROM tooltrial_runs").fetchone()[0]

        def submit(_):
            response = self.client.post(path, json=body)
            self.assertEqual(response.status_code, 200)
            return response.json()

        with ThreadPoolExecutor(max_workers=2) as pool:
            first, second = pool.map(submit, range(2))
        self.assertEqual(first, second)
        self.assertEqual(self.client.get(f"{path}/{key}").json(), first)
        for change, status in [
            ({"before": "search"}, 409), ({"digest": "0" * 64}, 409),
            ({"threshold": 45}, 422),
        ]:
            self.assertEqual(self.client.post(path, json=body | change).status_code, status)
        with db.connect() as execute:
            self.assertEqual(execute("SELECT count(*) FROM tooltrial_runs").fetchone()[0],
                             count + 2)
        self.assertEqual(db.get(first["baseline"]), first["a"])
        self.assertEqual(db.get(first["candidate"]), first["b"])
