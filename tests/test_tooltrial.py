import asyncio
import json
import sys
import tempfile
import unittest
from pathlib import Path
from shutil import copytree
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from tooltrial.__main__ import main, record, trace
from tooltrial.core import DEFAULT, Decision, Lab, regressions
from tooltrial.service import app, lab, render


class RoutingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lab = lab()
        cls.default = cls.lab.evaluate()
        cls.loose = cls.lab.evaluate("ml", 0.22)
        cls.decisions = [Decision(**d) for d in trace(cls.default)]

    def test_data_and_results(self):
        self.assertEqual(self.lab.n_train, 120)
        for report, correct, wrong in [
            (self.lab.evaluate("search"), 38, 15),
            (self.loose, 61, 5),
            (self.default, 50, 0),
        ]:
            s = report["summary"]
            self.assertEqual(
                (s["total"], s["correct"], s["wrong_writes"]), (72, correct, wrong)
            )

    def test_reference(self):
        snapshot = json.loads((DEFAULT / "reference.json").read_text(encoding="utf8"))
        self.assertEqual(snapshot["digest"], self.lab.digest)
        self.assertEqual(trace(snapshot), trace(self.default))

    def test_threshold_holds_back_writes(self):
        ranks = next(self.lab.rank([self.lab.cases[12].prompt]))
        self.assertEqual(self.lab.route(ranks, threshold=0.22), ["issue_refund"])
        self.assertEqual(self.lab.route(ranks), [])
        self.assertEqual(
            self.lab.route(ranks, threshold=ranks["ml"]["issue_refund"]),
            ["issue_refund"],
        )
        with self.assertRaises(ValueError):
            self.lab.route(ranks, threshold=float("nan"))

    def test_regressions_are_case_level(self):
        self.assertEqual(
            regressions(self.default, self.loose),
            ["tc013", "tc017", "tc025", "tc052", "tc068"],
        )
        with self.assertRaises(ValueError):
            regressions(self.default, dict(self.loose, digest="other"))

    def test_invalid_trace_rejected(self):
        d = self.decisions
        for items in [d[:-1], [*d, d[0]], [*d[:-1], Decision(id="x", calls=[])]]:
            with self.assertRaises(ValueError):
                self.lab.score(items)
        with self.assertRaises(ValueError):
            Decision(id="x", calls=["none"])

    def test_repeated_write_unknown_and_abstain(self):
        case = self.lab.by_id["tc019"]
        r = self.lab.grade(case, ["issue_refund", "issue_refund", "fake"])
        self.assertFalse(r["ok"])
        self.assertTrue(r["wrong_write"])
        self.assertEqual(r["unknown"], ["fake"])
        self.assertTrue(self.lab.grade(self.lab.by_id["tc068"], [])["ok"])

    def test_duplicate_detection(self):
        with tempfile.TemporaryDirectory() as d:
            path = copytree(DEFAULT, Path(d) / "data")
            with (path / "cases.jsonl").open("a", encoding="utf8") as f:
                f.write(
                    '{"id":"extra","prompt":"WHERE IS MY PARCEL?","expected":"track_order"}'
                )
            with self.assertRaisesRegex(ValueError, "Duplicate"):
                Lab(path)

    def test_export_escapes_html(self):
        with patch.object(
            self.lab, "export", return_value={"prompt": "</script><script>bad()"}
        ):
            self.assertNotIn("</script><script>bad()", render(self.lab))

    def test_http(self):
        with TestClient(app) as client:
            self.assertIn("Tool selection benchmark", client.get("/").text)
            self.assertEqual(client.get("/evaluate").json(), self.default)
            self.assertEqual(
                client.post("/score", json=trace(self.default)).json(), self.default
            )
            self.assertEqual(client.post("/score", json=[]).status_code, 422)
            self.assertEqual(
                client.post("/predict", json={"prompt": " "}).status_code, 422
            )
            self.assertEqual(client.get("/evaluate?threshold=2").status_code, 422)
            answer = client.post(
                "/predict", json={"prompt": "Where is my refund?"}
            ).json()
            self.assertEqual(answer["ml"]["calls"], ["check_refund"])

    def test_cli_exit_codes(self):
        with patch("tooltrial.__main__.Lab", return_value=self.lab):
            for threshold, expected in [(".22", 1), (".45", 0), ("1", 1)]:
                with patch.object(
                    sys,
                    "argv",
                    [
                        "tooltrial",
                        "eval",
                        "--threshold",
                        threshold,
                        "--against",
                        str(DEFAULT / "reference.json"),
                    ],
                ):
                    self.assertEqual(main(), expected)

    def test_ollama_contract_with_mock(self):
        def handler(request):
            payload = json.loads(request.content)
            self.assertNotIn("expected", payload["messages"][1])
            self.assertEqual(len(payload["tools"]), 10)
            return httpx.Response(
                200,
                json={
                    "done": True,
                    "message": {
                        "role": "assistant",
                        "tool_calls": [{"function": {"name": "track_order"}}],
                    },
                },
            )

        with (
            self.assertLogs("httpx", level="INFO"),
            httpx.Client(
                transport=httpx.MockTransport(handler), base_url="http://localhost"
            ) as client,
        ):
            items = list(record(self.lab, "mock", client))
        self.assertEqual(len(items), 72)
        self.assertEqual(items[0].calls, ["track_order"])


class IntegrationTests(unittest.TestCase):
    def test_real_stdio(self):
        async def check():
            params = StdioServerParameters(
                command=sys.executable, args=["-m", "tooltrial.service"]
            )
            async with (
                stdio_client(params) as (reader, writer),
                ClientSession(reader, writer) as session,
            ):
                await session.initialize()
                names = {t.name for t in (await session.list_tools()).tools}
                self.assertEqual(names, {"benchmark", "preview_route", "inspect_case"})
                for name, args, key in [
                    ("benchmark", {"threshold": 0.22}, "tc013"),
                    ("inspect_case", {"case_id": "tc068"}, "switch_plan"),
                    (
                        "preview_route",
                        {"prompt": "Where is my refund?"},
                        "check_refund",
                    ),
                ]:
                    result = await session.call_tool(name, args)
                    self.assertFalse(result.isError)
                    self.assertIn(key, result.content[0].text)

        asyncio.run(asyncio.wait_for(check(), timeout=90))
