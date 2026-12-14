"""All provider calls use HTTPX's in-memory transport."""

import io
import json
import logging
import tempfile
import unittest
from argparse import Namespace
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

import httpx

from tooltrial import hosted as h


def reply(*names):
    msg = {"role": "assistant", "content": None if names else "NO_TOOL"}
    if names:
        msg["tool_calls"] = [
            {"type": "function", "function": {"name": n, "arguments": "{}"}}
            for n in names
        ]
    return {
        "model": h.MODEL,
        "choices": [
            {"finish_reason": "tool_calls" if names else "stop", "message": msg}
        ],
        "usage": {"total_tokens": 187},
    }


class HostedTests(unittest.TestCase):
    def setUp(self):
        # MockTransport otherwise logs realistic-looking HTTP requests under MCP.
        logger = logging.getLogger("httpx")
        self.addCleanup(logger.setLevel, logger.level)
        logger.setLevel(logging.WARNING)
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.read_key = Mock(return_value="test-only-fake-key")
        self.out = io.StringIO()
        self.requests = []
        self.capture = self.root / "smoke" / "capture.json"

    def invoke(self, responses=(), mode="smoke", *, live=True, replay=False):
        scripted = iter(responses)

        def respond(req):
            self.requests.append(req)
            item = next(scripted)
            if isinstance(item, BaseException):
                raise item
            if isinstance(item, int):
                return httpx.Response(item, text="PRIVATE ERROR")
            return httpx.Response(200, json=item)

        args = Namespace(mode=mode, live=live, replay=replay)
        with (
            httpx.Client(transport=httpx.MockTransport(respond)) as client,
            redirect_stdout(self.out),
        ):
            h.run(args, self.root, client, self.read_key, lambda _: None)

    def test_offline_default(self):
        self.invoke(live=False)
        self.read_key.assert_not_called()
        self.assertFalse(self.requests)
        self.assertFalse(self.capture.exists())

    def test_cli_preview_and_replay_never_construct_http_client(self):
        self.invoke([reply(), reply(), reply()])
        # Use a separate root so the CLI cannot see any real capture.
        folder = self.root / "local-results" / "hosted" / "smoke"
        folder.mkdir(parents=True)
        (folder / "capture.json").write_bytes(self.capture.read_bytes())
        with (
            patch.object(h, "ROOT", self.root),
            patch.object(h.httpx, "Client", side_effect=AssertionError),
            patch.object(h.getpass, "getpass", side_effect=AssertionError),
            redirect_stdout(self.out),
        ):
            for args in (["smoke"], ["standard"], ["challenge"], ["smoke", "--replay"]):
                with patch.object(h.sys, "argv", ["hosted", *args]):
                    self.assertEqual(h.main(), 0)

    def test_live_flag_cannot_be_abbreviated(self):
        with (
            patch.object(h.sys, "argv", ["hosted", "smoke", "--l"]),
            patch.object(h.httpx, "Client", side_effect=AssertionError),
            redirect_stderr(self.out),
            self.assertRaises(SystemExit) as error,
        ):
            h.main()
        self.assertEqual(error.exception.code, 2)

    def test_hidden_prompt_fails_closed(self):
        with patch.object(h.sys.stdin, "isatty", return_value=False), self.assertRaises(h.HostedError):
            h.secret()
        with (
            patch.object(h.sys.stdin, "isatty", return_value=True),
            patch.object(h.getpass, "getpass", return_value="mock-only") as prompt,
        ):
            self.assertEqual(h.secret(), "mock-only")
            prompt.assert_called_once()
            prompt.side_effect = lambda _: h.warnings.warn("no echo control", h.getpass.GetPassWarning)
            with self.assertRaises(h.getpass.GetPassWarning):
                h.secret()

    def test_echoed_secret_and_malformed_abstention_rejected(self):
        for field, value in (("function_call", {}), ("refusal", False), ("tool_calls", {})):
            body = reply()
            body["choices"][0]["message"][field] = value
            with self.assertRaises(h.HostedError):
                self.invoke([body])
        with self.assertRaises(h.HostedError) as error:
            self.invoke([reply(self.read_key.return_value)])
        self.assertNotIn(self.read_key.return_value, self.out.getvalue() + str(error.exception))
        self.assertFalse(self.capture.exists())

    def test_interrupt_preserves_completed_decision(self):
        with self.assertRaises(KeyboardInterrupt):
            self.invoke([reply("check_refund"), KeyboardInterrupt()])
        records = json.loads(self.capture.read_text())["records"]
        self.assertEqual([r["decision"]["id"] for r in records], ["tc013"])
        self.invoke([reply("issue_refund"), reply()])
        self.assertEqual(len(self.requests), 4)
        self.assertEqual(self.requests[1].content, self.requests[2].content)
        self.assertIn('"correct": 3', self.out.getvalue())

    def test_smoke_request_and_redaction(self):
        response = reply("check_refund")
        response["choices"][0]["message"]["reasoning"] = "OMIT THIS"
        self.invoke([response, reply("issue_refund"), reply()])
        self.assertEqual(len(self.requests), 3)
        lab, cases, _ = h.plan("smoke")
        for req, case in zip(self.requests, cases, strict=True):
            self.assertEqual(str(req.url), h.URL)
            self.assertEqual(req.method, "POST")
            self.assertEqual(req.headers["Authorization"], "Bearer test-only-fake-key")
            body = json.loads(req.content)
            self.assertEqual(body["messages"], [
                {"role": "system", "content": h.SYSTEM},
                {"role": "user", "content": case.prompt},
            ])
            self.assertEqual(body, h.payload(lab.catalog, case.prompt))
            self.assertEqual(body["tool_choice"], "auto")
            self.assertEqual(len(body["tools"]), 10)
            self.assertTrue(all(t["type"] == "function" for t in body["tools"]))
            self.assertEqual(len(body["messages"]), 2)
            self.assertNotIn("expected", body["messages"][1])
            for case_id in h.SMOKE:
                self.assertNotIn(case_id, req.content.decode())
        stored = self.capture.read_text()
        for text in ("test-only-fake-key", "OMIT THIS", "money made it back"):
            self.assertNotIn(text, stored + self.out.getvalue())
        self.assertEqual(
            json.loads(stored)["records"][0]["usage"], {"total_tokens": 187}
        )
        self.assertIn('"correct": 3', self.out.getvalue())
        self.assertFalse((self.capture.parent / "decisions.jsonl").exists())

    def test_unexpected_write_is_scored(self):
        self.invoke([reply("issue_refund"), reply("issue_refund"), reply()])
        self.assertIn('"wrong_writes": 1', self.out.getvalue())

    def test_unknown_and_multiple_kept(self):
        decision = h.parse_response(reply("cancel_order", "invented"), "tc001")
        self.assertEqual(decision.calls, ["cancel_order", "invented"])

    def test_ambiguous_output_is_never_an_abstention(self):
        for reason, content in (
            ("length", "NO_TOOL"),
            ("stop", ""),
            ("stop", "issue_refund"),
        ):
            body = reply()
            body["choices"][0]["finish_reason"] = reason
            body["choices"][0]["message"]["content"] = content
            with self.assertRaises(h.HostedError):
                h.parse_response(body, "tc013")

    def test_rate_limit_resume_and_replay(self):
        with self.assertRaisesRegex(h.HostedError, "429"):
            self.invoke([reply("check_refund"), 429])
        self.assertEqual(len(self.requests), 2)
        self.assertFalse((self.capture.parent / "report.json").exists())
        with self.assertRaisesRegex(h.HostedError, "Incomplete"):
            self.invoke(live=False, replay=True)
        self.invoke([reply("issue_refund"), reply()])
        self.assertEqual(len(self.requests), 4)
        self.assertEqual(len(json.loads(self.capture.read_text())["records"]), 3)
        self.invoke(live=False, replay=True)
        with self.assertRaisesRegex(h.HostedError, "already complete"):
            self.invoke()
        self.assertEqual(self.read_key.call_count, 2)
        self.assertEqual(len(self.requests), 4)

    def test_no_retry_on_errors(self):
        for failure in (
            401,
            403,
            500,
            307,
            httpx.ReadTimeout("PRIVATE ERROR"),
            {},
            {"model": "other"},
        ):
            with self.assertRaises(h.HostedError) as exc:
                self.invoke([failure])
            self.assertNotIn("PRIVATE ERROR", str(exc.exception))
        self.assertEqual(len(self.requests), 7)
        self.assertFalse(self.capture.exists())

    def test_input_digest_guard(self):
        with patch.dict(h.DIGESTS, standard="bad"), self.assertRaises(h.HostedError):
            self.invoke()
        self.read_key.assert_not_called()

    def test_bad_checkpoint_rejected_before_network(self):
        self.invoke([reply(), reply(), reply()])
        state = json.loads(self.capture.read_text())
        for key in ("model", "dataset", "template_sha256"):
            invalid = {**state, "meta": {**state["meta"], key: "changed"}}
            self.capture.write_text(json.dumps(invalid))
            with self.assertRaises(h.HostedError):
                self.invoke()
        state["records"][1] = state["records"][0]
        self.capture.write_text(json.dumps(state))
        with self.assertRaises(h.HostedError):
            self.invoke()
        self.assertEqual(len(self.requests), 3)

    def test_full_suite_exports_use_existing_grader(self):
        for mode, size in (("standard", 72), ("challenge", 32)):
            self.invoke([reply()] * size, mode=mode)
            folder = self.root / mode
            result = json.loads((folder / "report.json").read_text())
            self.assertEqual(result["summary"]["abstained"], size)
            self.assertIn("regressions", result["vs_classifier_045"])
            decisions = [
                h.Decision.model_validate_json(line)
                for line in (folder / "decisions.jsonl").read_text().splitlines()
            ]
            self.assertEqual(
                h.Lab(suite=mode).score(decisions)["summary"], result["summary"]
            )
        self.assertEqual(len(self.requests), 104)
