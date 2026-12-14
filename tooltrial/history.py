"""Store immutable runs and compare only decisions made on identical data."""

import json
import os
import sqlite3
from contextlib import closing, contextmanager
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import psycopg

from .core import regressions

CREATE = """
CREATE TABLE IF NOT EXISTS tooltrial_runs (
    id TEXT PRIMARY KEY, created_at TEXT NOT NULL, suite TEXT NOT NULL,
    router TEXT NOT NULL, threshold REAL, digest TEXT NOT NULL,
    trace_id TEXT NOT NULL, summary TEXT NOT NULL, results TEXT NOT NULL
)
"""


class History:
    def __init__(self, url=None, path=None):
        self.url = os.getenv("TOOLTRIAL_DATABASE_URL") if url is None else url
        self.path = Path(path or os.getenv("TOOLTRIAL_HISTORY", "local-runs.sqlite3"))
        self.backend = "postgresql" if self.url else "sqlite"

    @contextmanager
    def connect(self):
        if self.url:
            connection = psycopg.connect(self.url, connect_timeout=5)
        else:
            connection = sqlite3.connect(self.path, timeout=5)
        with closing(connection) as db, db:
            db.execute(CREATE)

            def execute(query, args=()):
                return db.execute(query.replace("?", "%s") if self.url else query, args)

            yield execute

    def save(self, suite, router, threshold, report, trace_id):
        metadata = {
            "id": uuid4().hex,
            "created_at": datetime.now(UTC).isoformat(),
            "suite": suite,
            "router": router,
            "threshold": threshold,
            "digest": report["digest"],
            "trace_id": trace_id,
        }
        with self.connect() as execute:
            execute(
                """INSERT INTO tooltrial_runs
                (id,created_at,suite,router,threshold,digest,trace_id,summary,results)
                VALUES (?,?,?,?,?,?,?,?,?)""",
                (
                    *metadata.values(),
                    json.dumps(report["summary"]),
                    json.dumps(report["rows"]),
                ),
            )
        return {**metadata, "summary": report["summary"]}

    def list(self, limit=30):
        with self.connect() as execute:
            records = execute(
                """SELECT id,created_at,suite,router,threshold,digest,trace_id,summary
                FROM tooltrial_runs ORDER BY created_at DESC, id DESC LIMIT ?""",
                (limit,),
            ).fetchall()
        keys = (
            "id",
            "created_at",
            "suite",
            "router",
            "threshold",
            "digest",
            "trace_id",
        )
        return [
            {**dict(zip(keys, row[:-1], strict=True)), "summary": json.loads(row[-1])}
            for row in records
        ]

    def get(self, run_id):
        with self.connect() as execute:
            record = execute(
                "SELECT digest, summary, results FROM tooltrial_runs WHERE id=?",
                (run_id,),
            ).fetchone()
        if not record:
            raise KeyError(run_id)
        return {
            "digest": record[0],
            "summary": json.loads(record[1]),
            "rows": json.loads(record[2]),
        }

    def compare(self, before, after):
        a, b = self.get(before), self.get(after)
        broken = regressions(a, b)
        old = {r["id"]: r for r in a["rows"]}
        return {
            "regressions": broken,
            "fixed": [r["id"] for r in b["rows"] if r["ok"] and not old[r["id"]]["ok"]],
            "new_wrong_writes": [
                r["id"]
                for r in b["rows"]
                if r["wrong_write"] and not old[r["id"]]["wrong_write"]
            ],
            "correct_delta": b["summary"]["correct"] - a["summary"]["correct"],
        }
