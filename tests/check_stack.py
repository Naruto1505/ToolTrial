"""Pipe into the isolated app container after check_production. Read only."""

import json
import os
import re
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlsplit

import httpx
import psycopg


def check_trace(spans, pair):
    trace = [s for s in spans if s["trace_id"] == pair["trace_id"]]
    roots = [s for s in trace if s["parent"] is None]
    assert len(roots) == 1 and roots[0]["name"] == "tooltrial.comparison"
    root = roots[0]
    meta = root["attributes"]
    assert meta["tooltrial.comparison_id"] == pair["id"]
    assert meta["tooltrial.baseline_id"] == pair["baseline"]
    assert meta["tooltrial.candidate_id"] == pair["candidate"]
    assert meta["tooltrial.digest"] == pair["config"]["digest"]
    children = [s for s in trace if s["parent"] == root["span_id"]]
    assert len(children) == 7 and len({s["span_id"] for s in trace}) == 8
    scores = [s["attributes"] for s in children if s["name"] == "tooltrial.score"]
    assert {s["tooltrial.method"] for s in scores} == set(pair["chart"])
    assert all(s["tooltrial.suite"] == pair["config"]["suite"] for s in scores)
    for score in scores:
        assert score["tooltrial.correct"] == pair["chart"][score["tooltrial.method"]]["correct"]
    assert any(s["name"] == "tooltrial.persist" and
               s["attributes"]["tooltrial.backend"] == "postgresql" for s in children)


def check():
    if not __debug__ or os.getuid() == 0:
        raise RuntimeError("Run with assertions enabled as the application user")
    url = os.environ["TOOLTRIAL_DATABASE_URL"]
    assert urlsplit(url).hostname == "db" and urlsplit(url).path == "/tooltrial"
    path = Path(os.environ["TOOLTRIAL_SPANS"])
    assert os.access(path, os.W_OK)
    text = path.read_text(encoding="utf8")
    for value in (urlsplit(url).password, "postgresql://", "authorization", "api_key",
                  "Where is my refund?", "tt-privacy-probe"):
        assert value.lower() not in text.lower()
    spans = [json.loads(line) for line in text.splitlines()]
    for s in spans:
        for key, length in [("trace_id", 32), ("span_id", 16)]:
            assert re.fullmatch("[0-9a-f]+", s[key]) and len(s[key]) == length and int(s[key], 16)
        assert set(s["attributes"]) <= {
            "tooltrial." + k for k in ("comparison_id", "digest", "method", "suite", "correct",
                                       "backend", "baseline_id", "candidate_id")
        }
    with httpx.Client(base_url="http://127.0.0.1:8000", trust_env=False, timeout=15) as api:
        for route in ("/", "/docs", "/ToolTrial.html", "/app/", "/openapi.json"):
            assert api.get(route).status_code == 200
        for route in ("/app/missing", "/api/missing"):
            assert api.get(route).status_code == 404
        assert api.get("/api/capabilities").json()["backend"] == "postgresql"
        history = api.get("/comparisons").json()
        assert len(history) == 2
        assert {p["config"]["suite"] for p in history} == {"standard", "challenge"}
        with psycopg.connect(url, connect_timeout=5) as db:
            db.execute("SET TRANSACTION READ ONLY")
            assert db.execute("SELECT count(*) FROM tooltrial_runs").fetchone() == (4,)
            for p in history:
                pair = api.get("/comparisons/" + p["id"]).json()
                assert api.get("/api/comparisons/" + p["id"]).json() == pair
                row = db.execute(
                    """SELECT c.trace_id, a.id, b.id, a.trace_id, b.trace_id,
                              a.results, b.results, a.digest, b.digest
                       FROM tooltrial_comparisons c
                       JOIN tooltrial_runs a ON a.id=c.baseline
                       JOIN tooltrial_runs b ON b.id=c.candidate WHERE c.id=%s""",
                    (p["id"],),
                ).fetchone()
                assert row[:5] == (p["trace_id"], p["baseline"], p["candidate"],
                                   p["trace_id"], p["trace_id"])
                for i, key in enumerate(("a", "b")):
                    assert json.loads(row[5+i]) == pair[key]["rows"]
                    assert row[7+i] == pair[key]["digest"] == p["config"]["digest"]
                check_trace(spans, pair)
                digest = sha256(json.dumps(pair, sort_keys=True).encode()).hexdigest()
                print(p["config"]["suite"], p["id"], digest)


if __name__ == "__main__":
    check()
