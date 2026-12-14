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


PAIRS = """
CREATE TABLE IF NOT EXISTS tooltrial_comparisons (
    id TEXT PRIMARY KEY, created_at TEXT NOT NULL, config TEXT NOT NULL,
    baseline TEXT NOT NULL REFERENCES tooltrial_runs(id) DEFERRABLE INITIALLY DEFERRED,
    candidate TEXT NOT NULL REFERENCES tooltrial_runs(id) DEFERRABLE INITIALLY DEFERRED,
    chart TEXT NOT NULL, trace_id TEXT NOT NULL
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
            if not self.url:
                db.execute("PRAGMA foreign_keys = ON")
            db.execute(CREATE)
            db.execute(PAIRS)

            def execute(query, args=()):
                return db.execute(query.replace("?", "%s") if self.url else query, args)

            yield execute

    def save(self, suite, router, threshold, report, trace_id):
        with self.connect() as execute:
            return self._insert(execute, uuid4().hex, suite, router, threshold, report, trace_id)

    @staticmethod
    def _insert(execute, run_id, suite, router, threshold, report, trace_id):
        metadata = {
            "id": run_id,
            "created_at": datetime.now(UTC).isoformat(),
            "suite": suite,
            "router": router,
            "threshold": threshold,
            "digest": report["digest"],
            "trace_id": trace_id,
        }
        execute(
            """INSERT INTO tooltrial_runs
            (id,created_at,suite,router,threshold,digest,trace_id,summary,results)
            VALUES (?,?,?,?,?,?,?,?,?)""",
            (*metadata.values(), json.dumps(report["summary"]), json.dumps(report["rows"])),
        )
        return {**metadata, "summary": report["summary"]}

    def save_pair(self, key, config, chart, runs, trace_id):
        ids = [uuid4().hex, uuid4().hex]
        with self.connect() as execute:
            # Reserve the key before inserting runs. Deferred FKs are checked at commit.
            inserted = execute(
                """INSERT INTO tooltrial_comparisons
                (id,created_at,config,baseline,candidate,chart,trace_id)
                VALUES (?,?,?,?,?,?,?) ON CONFLICT(id) DO NOTHING""",
                (key, datetime.now(UTC).isoformat(), json.dumps(config), *ids,
                 json.dumps(chart), trace_id),
            ).rowcount
            if inserted:
                for run_id, (router, threshold, report) in zip(ids, runs, strict=True):
                    if report["digest"] != config["digest"]:
                        raise ValueError("Dataset mismatch")
                    self._insert(execute, run_id, config["suite"], router, threshold,
                                 report, trace_id)
            elif json.loads(execute(
                "SELECT config FROM tooltrial_comparisons WHERE id=?", (key,)
            ).fetchone()[0]) != config:
                raise ValueError("Key already belongs to a different comparison")

    def pairs(self, key=None):
        fields = "id,created_at,config,baseline,candidate,trace_id"
        if key:
            fields += ",chart"
        with self.connect() as execute:
            records = execute(
                f"SELECT {fields} FROM tooltrial_comparisons " +
                ("WHERE id=?" if key else "ORDER BY created_at DESC,id DESC LIMIT 100"),
                (key,) if key else (),
            ).fetchall()
        return [
            dict(id=r[0], created_at=r[1], config=json.loads(r[2]),
                 baseline=r[3], candidate=r[4], trace_id=r[5],
                 **({"chart": json.loads(r[6])} if key else {}))
            for r in records
        ]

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
        return self.changes(self.get(before), self.get(after))

    @staticmethod
    def changes(a, b):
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
