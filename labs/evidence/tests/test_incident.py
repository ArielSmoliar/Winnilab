"""Importer boundaries and the relationship between observations and effects."""
import json
from pathlib import Path

import pytest

from evidence_lab.incident import FORMAT, ISSUES, MAX_BYTES, read, reconstruct

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "incident"


@pytest.fixture
def records():
    trace = read(EXAMPLE / "trace.json")
    spans = trace["resourceSpans"][0]["scopeSpans"][0]["spans"]
    return trace, read(EXAMPLE / "ledger.json"), spans


def test_example_with_and_without_ledger(records):
    trace, ledger, spans = records
    full = reconstruct(trace, ledger)
    assert full == dict(
        format=FORMAT, verdict="duplicate", amount_cents=4800, completeness="complete", issues=[],
        attempts=[
            dict(attempt=1, start_ms=0, end_ms=100, outcome="timeout", receipt=None),
            dict(attempt=2, start_ms=100, end_ms=110, outcome="success", receipt="R-1"),
        ],
        commits=[
            dict(attempt=2, at_ms=110, amount_cents=4800, receipt="R-1"),
            dict(attempt=1, at_ms=560, amount_cents=4800, receipt="R-2"),
        ])
    missing = reconstruct(trace)
    assert missing["verdict"] == "inconclusive" and missing["completeness"] == "missing"
    assert missing["issues"] and missing["commits"] == []
    assert missing["attempts"] == full["attempts"]
    # Numeric OTLP integers and decimal strings should normalize identically,
    # even when absolute nanosecond timestamps exceed JS's safe integer range.
    for span in spans:
        for key in ("startTimeUnixNano", "endTimeUnixNano"):
            span[key] = int(span[key]) + 17
        for attr in span.get("attributes", []):
            if "intValue" in attr["value"]:
                attr["value"]["intValue"] = int(attr["value"]["intValue"])
    assert reconstruct(trace, ledger) == full
    ledger["commits"].pop(0)
    assert reconstruct(trace, ledger)["verdict"] == "single"
    del ledger["complete"]
    partial = reconstruct(trace, ledger)
    assert partial["verdict"] == "inconclusive" and partial["completeness"] == "partial"


@pytest.mark.parametrize("field", ["receipt", "span_id"])
def test_missing_post_link_does_not_invent_receipt_or_attempt(records, field):
    trace, ledger, _ = records
    del ledger["commits"][0][field]
    report = reconstruct(trace, ledger)
    assert report["verdict"] == "inconclusive"
    assert report["commits"][1]["receipt" if field == "receipt" else "attempt"] is None


@pytest.mark.parametrize("edit", [
    "missing_span", "missing_trace", "missing_operation", "missing_reply", "receipt_on_timeout",
    "overlap", "foreign_amount", "foreign_trace", "foreign_operation", "missing_ledger_id",
    "different_post",
])
def test_trace_disagreements(records, edit):
    trace, ledger, (_, original, retry) = records
    fields = {row["key"]: row["value"] for row in retry["attributes"]}
    if edit == "missing_span":
        del original["spanId"]
    elif edit == "missing_trace":
        del retry["traceId"]
    elif edit == "missing_operation":
        retry["attributes"].pop(0)
    elif edit == "missing_reply":
        retry["attributes"].pop()
    elif edit == "receipt_on_timeout":
        original["attributes"].append(retry["attributes"][-1])
    elif edit == "overlap":
        retry["startTimeUnixNano"] = str(int(retry["startTimeUnixNano"]) - 1_000_000)
    elif edit == "foreign_amount":
        fields["winnilab.amount_cents"]["intValue"] = "4100"
    elif edit == "foreign_trace":
        retry["traceId"] = "3" * 32
    elif edit == "foreign_operation":
        fields["winnilab.operation_id"]["stringValue"] = "different"
    elif edit == "missing_ledger_id":
        del ledger["operation_id"]
    elif edit == "different_post":
        ledger["commits"][0]["amount_cents"] = 1
    report = reconstruct(trace, ledger)
    assert report["verdict"] == "inconclusive"
    assert report["issues"] and set(report["issues"]) <= set(ISSUES)


@pytest.mark.parametrize("value", [False, 0, -1, 4.8, None, "4", 1_000_001, [], {}])
def test_ledger_amount_must_be_integer_cents(records, value):
    trace, ledger, _ = records
    ledger["commits"][0]["amount_cents"] = value
    with pytest.raises(ValueError):
        reconstruct(trace, ledger)


@pytest.mark.parametrize("key,value", [
    ("attributes", "secret"), ("spanId", "0"*16), ("traceId", "bad"),
    ("status", {"code": True}), ("kind", 2), ("endTimeUnixNano", True),
    ("endTimeUnixNano", "18446744073709551616"), ("endTimeUnixNano", "1"),
    ("endTimeUnixNano", "1767225600100000001"),
    ("endTimeUnixNano", "1767226600100000000"),
])
def test_invalid_spans(records, key, value):
    trace, ledger, (_, original, _) = records
    original[key] = value
    with pytest.raises(ValueError):
        reconstruct(trace, ledger)


def test_prevent_disguised_and_duplicate_attributes(records):
    trace, ledger, (_, original, _) = records
    fields = original["attributes"]
    fields.append(fields[0])
    with pytest.raises(ValueError):
        reconstruct(trace, ledger)
    fields.pop()
    fields[1]["value"]["stringValue"] = "secret"
    with pytest.raises(ValueError):
        reconstruct(trace, ledger)
    fields[1]["value"] = {"intValue": True}
    with pytest.raises(ValueError):
        reconstruct(trace, ledger)


def test_count_limits(records):
    trace, ledger, spans = records
    spans.extend([{}] * 253)
    ledger["commits"] *= 16
    assert reconstruct(trace, ledger)["verdict"] == "inconclusive"
    spans.append({})
    with pytest.raises(ValueError):
        reconstruct(trace, ledger)
    spans.pop()
    ledger["commits"].append(ledger["commits"][0])
    with pytest.raises(ValueError):
        reconstruct(trace, ledger)


@pytest.mark.parametrize("raw", [
    b'{"secret":1,"secret":2}', b'{"secret":NaN}', b'{"secret":1e999}',
    b'{"secret":"\\ud800"}', b'{"secret":1}\xff', b'["secret"]',
    b'{"secret":' + b'['*40 + b'0' + b']'*40 + b'}',
    b'{"secret":1}' + b' '*MAX_BYTES,
])
def test_reader_errors_hide_input(tmp_path, raw):
    target = tmp_path / "secret.json"
    for exists in (False, True):
        if exists:
            target.write_bytes(raw)
        with pytest.raises(ValueError) as caught:
            read(target)
        assert "secret" not in str(caught.value)


def test_drop_unrelated_fields_and_preserve_effects(records, tmp_path):
    trace, ledger, spans = records
    report = reconstruct(trace, ledger)
    spans[1]["attributes"].append({"key": "cost", "value": {"doubleValue": 1.25}})
    spans[1]["events"] = [{"name": "customer-note", "attributes": [{"key": "secret"}]}]
    ledger["commits"][1]["notes"] = ["secret"]
    path = tmp_path / "trace.json"
    path.write_text(json.dumps(trace))
    assert reconstruct(read(path), ledger) == report
