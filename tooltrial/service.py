"""Local HTTP and MCP interfaces. These tools never dispatch the proposed calls."""

import json
from typing import Annotated

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel, Field

from .core import FLOOR, ROOT, WRITE, Decision
from .runs import Router, Suite, api, comparisons, evaluate_router, replay
from .runs import engine as lab


def render(engine, live=False):
    payload = engine.export()
    payload["live"] = live
    payload["suite"] = engine.suite
    datasets = {}
    for name in ("standard", "challenge"):
        built_in = lab(name)
        if name == engine.suite and engine.digest != built_in.digest:
            datasets = {}
            break
        datasets[name] = {
            "digest": built_in.digest,
            "cases": [r.model_dump() for r in built_in.cases],
            "recordings": {
                router: [r["calls"] for r in replay(built_in, router)["rows"]]
                for router in ("qwen", "qwen-few")
            },
        }
    payload["datasets"] = datasets
    template = (ROOT / "tooltrial" / "dashboard.html").read_text(encoding="utf8")
    data = json.dumps(payload, ensure_ascii=True, separators=(",", ":")).replace(
        "<", r"\u003c"
    )
    return template.replace("/*__MODEL__*/ null", data)


app = FastAPI(title="ToolTrial", version="2.0.0")
app.include_router(api)
app.include_router(comparisons)
# React uses the same paths with Vite's development proxy and in the image.
app.include_router(comparisons, prefix="/api", include_in_schema=False)
web = ROOT / "frontend" / "dist"
if (web / "index.html").is_file():
    app.mount("/app", StaticFiles(directory=web, html=True), name="react")
mcp = FastMCP("ToolTrial")
Threshold = Annotated[float, Field(ge=FLOOR, le=1)]
Prompt = Annotated[str, Field(min_length=1, max_length=1000, pattern=r"\S")]


class Request(BaseModel):
    prompt: Prompt
    threshold: Threshold = WRITE


@mcp.tool()
def preview_route(prompt: Prompt, threshold: Threshold = WRITE) -> dict:
    """Compare search and ML on a support prompt. Return proposals only."""
    engine = lab()
    ranks = next(engine.rank([prompt]))
    return {
        k: {"calls": engine.route(ranks, k, threshold), "scores": scores}
        for k, scores in ranks.items()
    }


@mcp.tool()
def benchmark(threshold: Threshold = WRITE) -> dict:
    """Measure a write threshold on the bundled cases. Includes wrong write IDs."""
    report = lab().evaluate("ml", threshold)
    return {
        **report["summary"],
        "wrong_write_ids": [r["id"] for r in report["rows"] if r["wrong_write"]],
    }


@mcp.tool()
def inspect_case(case_id: str, threshold: Threshold = WRITE) -> dict:
    """Inspect an evaluation ID, its expected action and both routers' decisions."""
    row = lab().by_id.get(case_id)
    if not row:
        raise ValueError("Unknown case ID")
    return {**row.model_dump(), **preview_route(row.prompt, threshold)}


@app.get("/", response_class=HTMLResponse)
def dashboard():
    return render(lab(), live=True)


@app.get("/ToolTrial.html", include_in_schema=False)
def portable():
    return FileResponse(ROOT / "ToolTrial.html", media_type="text/html")


@app.post("/api/predict", include_in_schema=False)
@app.post("/predict")
def predict(req: Request):
    return preview_route(req.prompt, req.threshold)


@app.get("/evaluate")
def evaluate(
    threshold: Threshold = WRITE, suite: Suite = "standard", router: Router = "ml"
):
    return evaluate_router(lab(suite), router, threshold)


@app.post("/score")
def score(decisions: list[Decision], suite: Suite = "standard"):
    try:
        return lab(suite).score(decisions)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e


if __name__ == "__main__":
    mcp.run(transport="stdio")
