"""Isolated, opt-in JSON Lines export. Never log prompts, raw tool arguments or database URLs."""

import json
import os
from pathlib import Path
from threading import Lock

from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import (
    SimpleSpanProcessor,
    SpanExporter,
    SpanExportResult,
)
from opentelemetry.sdk.trace.sampling import ALWAYS_ON


class LocalExporter(SpanExporter):
    def __init__(self, path):
        self.path = Path(path)
        self.lock = Lock()

    def export(self, spans):
        with self.lock, self.path.open("a", encoding="utf8") as out:
            for span in spans:
                out.write(
                    json.dumps(
                        {
                            "trace_id": format(span.context.trace_id, "032x"),
                            "span_id": format(span.context.span_id, "016x"),
                            "parent": format(span.parent.span_id, "016x")
                            if span.parent
                            else None,
                            "name": span.name,
                            "duration_ms": round(
                                (span.end_time - span.start_time) / 1e6, 4
                            ),
                            "status": span.status.status_code.name,
                            "attributes": dict(span.attributes),
                        }
                    )
                    + "\n"
                )
        return SpanExportResult.SUCCESS


def make_tracer(path=None):
    destination = path or os.getenv("TOOLTRIAL_SPANS")
    # A requested local trace file is a complete experiment log.
    provider = TracerProvider(
        resource=Resource.create({"service.name": "tooltrial"}),
        sampler=ALWAYS_ON if destination else None,
    )
    if destination:
        provider.add_span_processor(SimpleSpanProcessor(LocalExporter(destination)))
    return provider.get_tracer("tooltrial.runs")


tracer = make_tracer()
