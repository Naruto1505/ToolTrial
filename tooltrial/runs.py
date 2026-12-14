"""A common scoring and persistence path for live baselines and recorded LLM decisions."""

import json
from functools import lru_cache
from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from .core import FLOOR, ROOT, WRITE, Decision, Lab, read_rows
from .history import History
from .telemetry import tracer

Suite = Literal["standard", "challenge"]
Router = Literal["ml", "search", "qwen", "qwen-few"]
api = APIRouter(prefix="/runs")
history = History()


@lru_cache(maxsize=2)
def engine(suite: Suite = "standard"):
    return Lab(suite=suite)


def replay(lab, router):
    if router not in {"qwen", "qwen-few"}:
        raise ValueError("Unknown replay")
    base = ROOT / "evidence" / f"{router}-{lab.suite}"
    metadata = json.loads(base.with_suffix(".json").read_text(encoding="utf8"))
    if metadata["dataset"] != lab.digest:
        raise ValueError("Recorded decisions belong to another dataset")
    decisions = read_rows(base.with_suffix(".jsonl"), Decision)
    report = lab.score(decisions)
    outputs = {r["id"]: r["output"] for r in metadata["samples"]}
    if report["summary"] != metadata["summary"] or any(
        outputs.get(d.id) != (d.calls[0] if d.calls else "none") or len(d.calls) > 1
        for d in decisions
    ):
        raise ValueError("Recorded decisions differ from the capture")
    return report


class RunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    suite: Suite = "standard"
    router: Router = "ml"
    threshold: float = Field(default=WRITE, ge=FLOOR, le=1)


@api.post("", status_code=201)
def create_run(request: RunRequest):
    with tracer.start_as_current_span("tooltrial.run") as root:
        lab = engine(request.suite)
        root.set_attributes(
            {
                "tooltrial.suite": request.suite,
                "tooltrial.router": request.router,
                "tooltrial.digest": lab.digest,
            }
        )
        threshold = request.threshold if request.router == "ml" else None
        if threshold is not None:
            root.set_attribute("tooltrial.threshold", threshold)
        with tracer.start_as_current_span("tooltrial.score") as span:
            report = (
                lab.evaluate(request.router, request.threshold)
                if request.router in ("search", "ml")
                else replay(lab, request.router)
            )
            span.set_attributes(
                {"tooltrial." + k: v for k, v in report["summary"].items()}
            )
        with tracer.start_as_current_span("tooltrial.persist") as db:
            db.set_attribute("tooltrial.backend", history.backend)
            saved = history.save(
                request.suite,
                request.router,
                threshold,
                report,
                format(root.get_span_context().trace_id, "032x"),
            )
        root.set_attribute("tooltrial.run_id", saved["id"])
        return saved


@api.get("")
def list_runs(limit: int = Query(30, ge=1, le=200)):
    return {"backend": history.backend, "runs": history.list(limit)}


@api.get("/compare")
def diff(before: str, after: str):
    try:
        return history.compare(before, after)
    except KeyError as exc:
        raise HTTPException(404, "Run not found") from exc
    except ValueError as exc:
        raise HTTPException(409, "Run datasets differ") from exc


@api.get("/{run_id}")
def detail(run_id: str):
    try:
        return history.get(run_id)
    except KeyError as exc:
        raise HTTPException(404, "Run not found") from exc
