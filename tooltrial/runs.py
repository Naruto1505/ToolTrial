"""A common scoring and persistence path for live baselines and recorded LLM decisions."""

import json
from functools import lru_cache
from typing import Literal, get_args

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from .core import FLOOR, ROOT, WRITE, Decision, Lab, read_rows
from .history import History
from .recorded import ROUTER, load_samples
from .telemetry import tracer

Suite = Literal["standard", "challenge"]
Router = Literal["ml", "search", "qwen", "qwen-few", "gpt-oss-120b"]
api = APIRouter(prefix="/runs")
history = History()


@lru_cache(maxsize=2)
def engine(suite: Suite = "standard"):
    return Lab(suite=suite)


def replay(lab, router):
    if router == ROUTER:
        return lab.score(load_samples(lab))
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


def evaluate_router(lab, router, threshold):
    if router in ("search", "ml"):
        return lab.evaluate(router, WRITE if threshold is None else threshold)
    return replay(lab, router)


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
            report = evaluate_router(lab, request.router, request.threshold)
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


comparisons = APIRouter()
Method = Literal["search", "base", "ml", "qwen", "qwen-few", "gpt-oss-120b"]


class ComparisonRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    suite: Suite
    digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    before: Method
    after: Method
    threshold: float = Field(strict=True, ge=FLOOR, le=1, multiple_of=0.01)


class SaveRequest(ComparisonRequest):
    id: str = Field(pattern=r"^[0-9a-f]{32}$")


@comparisons.get("/capabilities")
def capabilities():
    return {
        "version": 1,
        "suites": {s: engine(s).digest for s in get_args(Suite)},
        "routers": get_args(Router),
        "recorded": ["qwen", "qwen-few", ROUTER],
        "backend": history.backend,
    }


def evaluate_pair(req):
    lab = engine(req.suite)
    if lab.digest != req.digest:
        raise HTTPException(409, "Dataset mismatch")
    if req.before == req.after:
        raise HTTPException(422, "Select two different methods")
    reports = {}
    for method in get_args(Method):
        router = "ml" if method == "base" else method
        threshold = None
        if router == "ml":
            threshold = FLOOR if method == "base" else req.threshold
        with tracer.start_as_current_span("tooltrial.score") as span:
            report = evaluate_router(lab, router, threshold)
            span.set_attributes({"tooltrial.method": method, "tooltrial.suite": req.suite,
                                 "tooltrial.correct": report["summary"]["correct"]})
        reports[method] = router, threshold, report
    chart = {m: report["summary"] for m, (_, _, report) in reports.items()}
    return chart, [reports[req.before], reports[req.after]]


def result(metadata, a, b):
    if a["digest"] != b["digest"] or a["digest"] != metadata["config"]["digest"]:
        raise HTTPException(409, "Run datasets differ")
    return {**metadata, "a": a, "b": b, "changes": history.changes(a, b)}


@comparisons.post("/comparisons/preview")
def preview(req: ComparisonRequest):
    with tracer.start_as_current_span("tooltrial.preview"):
        chart, (a, b) = evaluate_pair(req)
        return result({"config": req.model_dump(), "chart": chart}, a[2], b[2])


@comparisons.get("/comparisons")
def recent():
    return history.pairs()


@comparisons.get("/comparisons/{key}")
def restore(key: str):
    records = history.pairs(key)
    if not records:
        raise HTTPException(404, "Comparison not found")
    pair = records[0]
    config = pair["config"]
    if engine(config["suite"]).digest != config["digest"]:
        raise HTTPException(409, "Stored dataset differs")
    # Pre-GPT comparisons have five bars. Extend the response only, leaving
    # the original two stored reports and immutable chart untouched.
    if ROUTER not in pair["chart"]:
        pair["chart"][ROUTER] = replay(engine(config["suite"]), ROUTER)["summary"]
    return result(pair, history.get(pair["baseline"]), history.get(pair["candidate"]))


@comparisons.post("/comparisons")
def persist(req: SaveRequest):
    with tracer.start_as_current_span("tooltrial.comparison") as root:
        root.set_attributes({"tooltrial.comparison_id": req.id, "tooltrial.digest": req.digest})
        chart, pair = evaluate_pair(req)
        with tracer.start_as_current_span("tooltrial.persist") as span:
            span.set_attribute("tooltrial.backend", history.backend)
            try:
                history.save_pair(req.id, req.model_dump(exclude={"id"}), chart, pair,
                                  format(root.get_span_context().trace_id, "032x"))
            except ValueError as exc:
                raise HTTPException(409, "Comparison or dataset conflict") from exc
        saved = restore(req.id)
        root.set_attributes({"tooltrial.baseline_id": saved["baseline"],
                             "tooltrial.candidate_id": saved["candidate"]})
        return saved
