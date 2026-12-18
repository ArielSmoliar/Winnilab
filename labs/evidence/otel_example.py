"""Exercise M13 with a real local OpenTelemetry SDK and fictional refund records.

The in-memory exporter never connects to a collector. The demo uses an explicit
clock so the two spans can be compared with the known service fixture.
"""
import json
from pathlib import Path

from google.protobuf.json_format import MessageToDict
from opentelemetry.exporter.otlp.proto.common.trace_encoder import encode_spans
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import SpanKind, StatusCode, set_span_in_context

from evidence_lab.incident import read, reconstruct


def collect():
    provider = TracerProvider(resource=Resource({"service.name": "synthetic-client"}))
    sink = InMemorySpanExporter()
    provider.add_span_processor(SimpleSpanProcessor(sink))
    tracer = provider.get_tracer("example")
    epoch = 1_767_225_600_000_000_000
    operation = "synthetic-sdk-order"
    parent = tracer.start_span("agent.refund", start_time=epoch)
    rows = []
    for number, start, stop, posting in ((1, 0, 100, 560), (2, 100, 110, 110)):
        span = tracer.start_span("refund.send", context=set_span_in_context(parent),
                                 start_time=epoch + start * 1_000_000, kind=SpanKind.CLIENT)
        span.set_attribute("winnilab.operation_id", operation)
        span.set_attribute("winnilab.attempt", number)
        span.set_attribute("winnilab.amount_cents", 4800)
        span.set_attribute("winnilab.outcome", "timeout" if number == 1 else "success")
        span.set_status(StatusCode.ERROR if number == 1 else StatusCode.OK)
        receipt = f"sdk-credit-{number}"
        if number == 2:
            span.set_attribute("winnilab.receipt", receipt)
        rows.append(dict(span_id=f"{span.get_span_context().span_id:016x}", receipt=receipt,
                         amount_cents=4800, at_ms=posting))
        span.end(end_time=epoch + stop * 1_000_000)
    parent.end(end_time=epoch + 110 * 1_000_000)
    ledger = dict(trace_id=f"{parent.get_span_context().trace_id:032x}",
                  operation_id=operation, complete=True, commits=rows)
    proto = encode_spans(sink.get_finished_spans())
    provider.shutdown()

    # OTLP JSON uses hexadecimal identifiers, unlike generic protobuf JSON.
    payload = MessageToDict(proto, use_integers_for_enums=True)
    spans = proto.resource_spans[0].scope_spans[0].spans
    for span, obj in zip(spans, payload["resourceSpans"][0]["scopeSpans"][0]["spans"], strict=True):
        obj.update(traceId=span.trace_id.hex(), spanId=span.span_id.hex())
        if span.parent_span_id:
            obj["parentSpanId"] = span.parent_span_id.hex()
    return payload, ledger


if __name__ == "__main__":
    trace, record = collect()
    report = reconstruct(trace, record)
    reference = Path(__file__).resolve().parents[2] / "docs/demos/m13-incident.json"
    assert report == read(reference)
    print(json.dumps(report, indent=2))
