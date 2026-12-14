"""Train a small router, compare it with catalog search and score proposed calls."""

import hashlib
import itertools
import json
import re
from pathlib import Path
from typing import Literal

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, field_validator
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from threadpoolctl import threadpool_limits

ROOT = Path(__file__).resolve().parents[1]
DEFAULT = ROOT / "data"
FLOOR = 0.22
WRITE = 0.45
SIMILARITY = 0.12


class Row(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    id: str = Field(min_length=1, max_length=80)
    prompt: str = Field(min_length=1, max_length=1000)
    expected: str


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    id: str = Field(min_length=1, max_length=80)
    calls: list[str] = Field(max_length=50)

    @field_validator("calls")
    @classmethod
    def valid_names(cls, names):
        if any(not s or len(s) > 128 or s == "none" for s in names):
            raise ValueError("Use [] to abstain or provide nonempty tool names")
        return names


def read_rows(path, schema):
    return [
        schema.model_validate_json(s)
        for s in path.read_text(encoding="utf-8-sig").splitlines()
        if s.strip()
    ]


def features(text):
    """One shared vocabulary of word unigrams, bigrams and boundary trigrams."""
    words = re.findall("[a-z0-9]+", text.lower())
    yield from words
    for a, b in itertools.pairwise(words):
        yield a + " " + b
    for w in words:
        padded = "^" + w + "$"
        for i in range(len(w)):
            yield "#" + padded[i : i + 3]


def summarize(rows):
    n = len(rows)
    correct = sum(r["ok"] for r in rows)
    write_errors = sum(r["wrong_write"] for r in rows)
    return {
        "total": n,
        "correct": correct,
        "accuracy": correct / n,
        "wrong_writes": write_errors,
        "abstained": sum(not r["calls"] for r in rows),
        "unknown": sum(bool(r["unknown"]) for r in rows),
    }


class Lab:
    def __init__(self, directory=DEFAULT, suite="standard"):
        if suite not in {"standard", "challenge"}:
            raise ValueError("Invalid suite")
        self.suite = suite
        directory = Path(directory)
        self.catalog = TypeAdapter(
            dict[str, tuple[Literal["read", "write"], str]]
        ).validate_json((directory / "catalog.json").read_bytes())
        if not self.catalog or any(
            k == "none"
            or not re.fullmatch(r"[a-z][a-z0-9_]{0,63}", k)
            or not v[1].strip()
            for k, v in self.catalog.items()
        ):
            raise ValueError(
                "Invalid catalog. Use snake_case tool names and descriptions"
            )
        train = read_rows(directory / "train.jsonl", Row)
        standard = read_rows(directory / "cases.jsonl", Row)
        self.cases = (
            standard
            if suite == "standard"
            else read_rows(directory / "challenge.jsonl", Row)
        )
        rows = train + self.cases
        all_rows = rows if suite == "standard" else rows + standard
        if not self.cases or len({r.id for r in all_rows}) != len(all_rows):
            raise ValueError("Need evaluation cases and unique IDs")
        if len({tuple(features(r.prompt)) for r in all_rows}) != len(all_rows):
            raise ValueError("Duplicate prompt within or across splits")
        labels = set(self.catalog) | {"none"}
        if {r.expected for r in train} != labels or any(
            r.expected not in labels for r in self.cases
        ):
            raise ValueError("Train every tool and none. Check all label names")
        self.by_id = {r.id: r for r in self.cases}
        self.digest = hashlib.sha256(
            json.dumps(
                [self.catalog, [r.model_dump() for r in rows]], ensure_ascii=True
            ).encode()
        ).hexdigest()
        # Fit without any evaluation prompt. Include catalog descriptions for both methods.
        docs = [k + " " + v[1] for k, v in self.catalog.items()]
        self.vec = TfidfVectorizer(analyzer=features)
        x = self.vec.fit_transform(docs + [r.prompt for r in train])
        self.docs = x[: len(docs)]
        self.model = LogisticRegression(C=12, max_iter=500, random_state=0, tol=1e-7)
        with threadpool_limits(limits=1, user_api="blas"):
            self.model.fit(x, list(self.catalog) + [r.expected for r in train])
        self.n_train = len(train)

    def rank(self, prompts):
        x = self.vec.transform(prompts)
        baseline = (x @ self.docs.T).toarray()
        scores = self.model.predict_proba(x)
        for b, p in zip(baseline, scores, strict=False):
            yield {
                "search": dict(zip(self.catalog, b.tolist(), strict=False)),
                "ml": dict(zip(self.model.classes_.tolist(), p.tolist(), strict=False)),
            }

    def route(self, ranks, method="ml", threshold=WRITE):
        if not FLOOR <= threshold <= 1:
            raise ValueError(f"Write threshold must be between {FLOOR} and 1")
        best = max(ranks[method], key=ranks[method].get)
        if best == "none":
            return []
        cutoff = (
            SIMILARITY
            if method == "search"
            else (threshold if self.catalog[best][0] == "write" else FLOOR)
        )
        return [best] if ranks[method][best] >= cutoff else []

    def grade(self, case, calls):
        expected = [] if case.expected == "none" else [case.expected]
        ok = calls == expected
        unknown = [t for t in calls if t not in self.catalog]
        write = any(t in self.catalog and self.catalog[t][0] == "write" for t in calls)
        return {
            **case.model_dump(),
            "calls": calls,
            "ok": ok,
            "unknown": unknown,
            "wrong_write": write and not ok,
        }

    def score(self, decisions):
        index = {d.id: d.calls for d in decisions}
        if len(index) != len(decisions) or index.keys() != self.by_id.keys():
            raise ValueError("Supply exactly one decision per evaluation ID, no extras")
        rows = [self.grade(r, index[r.id]) for r in self.cases]
        return {"digest": self.digest, "summary": summarize(rows), "rows": rows}

    def evaluate(self, method="ml", threshold=WRITE):
        ranking = self.rank([r.prompt for r in self.cases])
        return self.score(
            [
                Decision(id=r.id, calls=self.route(q, method, threshold))
                for r, q in zip(self.cases, ranking, strict=False)
            ]
        )

    def export(self):
        # Static browser inference uses numeric weights, never a pickled model.
        coef, intercept = self.model.coef_, self.model.intercept_
        if len(coef) == 1:  # binary sklearn models store a single log-odds vector
            coef = np.vstack([np.zeros_like(coef), coef])
            intercept = np.array([0.0, intercept[0]])
        return {
            "catalog": self.catalog,
            "digest": self.digest,
            "train": self.n_train,
            "cases": [r.model_dump() for r in self.cases],
            "vocab": self.vec.get_feature_names_out().tolist(),
            "idf": self.vec.idf_.tolist(),
            "classes": self.model.classes_.tolist(),
            "weights": coef.tolist(),
            "bias": intercept.tolist(),
            "docs": self.docs.toarray().tolist(),
            "floor": FLOOR,
            "write": WRITE,
            "similarity": SIMILARITY,
        }


def regressions(before, after):
    if before["digest"] != after["digest"]:
        raise ValueError(
            "Dataset or catalog changed. Review before refreshing the reference"
        )
    old = {r["id"]: r for r in before["rows"]}
    return [
        r["id"]
        for r in after["rows"]
        if (old[r["id"]]["ok"] and not r["ok"])
        or (not old[r["id"]]["wrong_write"] and r["wrong_write"])
        or (not old[r["id"]]["unknown"] and r["unknown"])
    ]
