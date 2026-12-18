"""Independent M13 audit. None of these inputs come from the demo generator."""
from copy import deepcopy
import json

import pytest

from evidence_lab.incident import reconstruct
from evidence_lab.incident_cli import main


TRACE = "abcdef0123456789" * 2
FIRST = "deadbeef01234567"
SECOND = "bb00bb00bb00bb00"
START = 1_800_000_000_000_000_000
MARKER = "private-canary"


def records():
    def field(name, value):
        kind = "intValue" if type(value) is int else "stringValue"
        return {"key": "winnilab." + name, "value": {kind: str(value)}}

    def attempt(number, span_id, start, end, outcome):
        attrs = [field("operation_id", MARKER), field("amount_cents", 3151),
                 field("attempt", number), field("outcome", outcome),
                 {"key": "customer.email", "value": {"stringValue": MARKER + "@example.invalid"}}]
        if outcome == "success":
            attrs.append(field("receipt", MARKER + "-ok"))
        return dict(traceId=TRACE, spanId=span_id, name=MARKER, kind=3,
                    startTimeUnixNano=str(START + start * 1_000_000),
                    endTimeUnixNano=str(START + end * 1_000_000),
                    attributes=attrs, status={"message": MARKER})

    # The retry appears first in a different scope. A log exporter need not
    # flush in the order spans began, nor in the order effects committed.
    original = attempt(1, FIRST, 0, 117, "timeout")
    retry = attempt(2, SECOND, 117, 127, "success")
    trace = {"resourceSpans": [{
        "resource": {"attributes": [field("unrelated", MARKER)]},
        "scopeSpans": [{"spans": [retry]}, {"spans": [original]}],
    }]}
    ledger = dict(trace_id=TRACE, operation_id=MARKER, complete=True, commits=[
        dict(span_id=FIRST, receipt=MARKER + "-late", amount_cents=3151, at_ms=321),
        dict(span_id=SECOND, receipt=MARKER + "-ok", amount_cents=3151, at_ms=127),
    ])
    return trace, ledger


def assert_private(text):
    for sensitive in (TRACE, FIRST, SECOND, str(START), MARKER, "customer.email"):
        assert sensitive not in text.lower()


def test_evidence_identity_does_not_depend_on_batch_layout_or_source_aliases():
    trace, ledger = records()
    original = deepcopy((trace, ledger))
    expected = reconstruct(trace, ledger)
    assert (trace, ledger) == original
    assert expected["verdict"] == "duplicate"
    assert_private(json.dumps(expected))
    assert [(c["attempt"], c["receipt"], c["at_ms"]) for c in expected["commits"]] == [
        (2, "R-1", 127), (1, "R-2", 321)]
    assert expected["attempts"][1]["receipt"] == "R-1"
    # Keep the facts but rename all opaque keys and shift the epoch.
    ledger["commits"].reverse()
    for commit in ledger["commits"]:
        commit["span_id"] = commit["span_id"].upper()
    for scope in trace["resourceSpans"][0]["scopeSpans"]:
        for span in scope["spans"]:
            span["attributes"].reverse()
            for key in ("startTimeUnixNano", "endTimeUnixNano"):
                span[key] = str(int(span[key]) + 61_000_000_000)
    trace["resourceSpans"][0]["scopeSpans"].reverse()
    trace, ledger = json.loads(json.dumps([trace, ledger]).replace(MARKER, "alternate"))
    assert reconstruct(trace, ledger) == expected


@pytest.mark.parametrize("conflict", [
    "foreign_trace", "foreign_operation", "unrelated_span", "reused_receipt",
    "two_commits_one_attempt", "retry_precedes_send", "success_before_commit",
    "different_receipt", "incomplete_both", "incomplete_one", "empty", "unseen_retry",
])
def test_uncertain_links_never_certify_the_ledger(conflict):
    trace, ledger = records()
    original, retry = ledger["commits"]
    if conflict == "foreign_trace":
        ledger["trace_id"] = "b" * 32
    elif conflict == "foreign_operation":
        ledger["operation_id"] = MARKER + "-other"
    elif conflict == "unrelated_span":
        original["span_id"] = "a" * 16
    elif conflict == "reused_receipt":
        original["receipt"] = retry["receipt"]
    elif conflict == "two_commits_one_attempt":
        original["span_id"] = SECOND
    elif conflict == "retry_precedes_send":
        retry["at_ms"] = 116
    elif conflict == "success_before_commit":
        retry["at_ms"] = 128
    elif conflict == "different_receipt":
        retry["receipt"] = MARKER + "-wrong"
    elif conflict.startswith("incomplete"):
        ledger["complete"] = False
        if conflict == "incomplete_one":
            ledger["commits"] = [retry]
    elif conflict == "empty":
        ledger["commits"] = []
    elif conflict == "unseen_retry":
        ledger["commits"] = [original]
    report = reconstruct(trace, ledger)
    assert report["verdict"] == "inconclusive" and report["issues"]
    assert_private(json.dumps(report))


def save(path, obj):
    path.write_text(json.dumps(obj), encoding="utf-8")
    return str(path)


def test_check_exit_codes_and_verify_against_source(tmp_path, capsys):
    trace, ledger = records()
    spans = save(tmp_path / "spans.json", trace)
    service = save(tmp_path / "service.json", ledger)
    result = str(tmp_path / "report.json")
    assert main(["analyze", spans, service, "-o", result]) == 0
    assert main(["check", spans, service]) == 1
    assert main(["check", spans]) == 3
    assert main(["verify", result, spans, service]) == 0
    saved = (tmp_path / "report.json").read_text(encoding="utf-8")
    assert_private(saved)
    ledger["commits"].pop(0)
    save(tmp_path / "service.json", ledger)
    assert main(["check", spans, service]) == 0
    assert main(["verify", result, spans, service]) == 2
    ledger["complete"] = False
    save(tmp_path / "service.json", ledger)
    assert main(["check", spans, service]) == 3
    assert (tmp_path / "report.json").read_text(encoding="utf-8") == saved
    out, err = capsys.readouterr()
    assert_private(out + err)


@pytest.mark.parametrize("bad", [
    b'{"private-canary":0,"private-canary":true}',
    b'{"private-canary":"bad\\xescape"}',
    b'{"private-canary":1e9999}',
    b"private-canary\xff",
])
def test_reject_bad_input_without_echoing_keys_or_file_names(tmp_path, capsys, bad):
    source, destination = tmp_path / (MARKER + ".json"), tmp_path / "out.json"
    source.write_bytes(bad)
    assert main(["analyze", str(source), "-o", str(destination)]) == 2
    assert not destination.exists()
    out, err = capsys.readouterr()
    assert_private(out + err)


def test_untagged_spans_only_affect_matching_when_a_join_key_is_ambiguous():
    trace, ledger = records()
    expected = reconstruct(trace, ledger)
    untagged = dict(traceId="b" * 32, spanId=FIRST.upper(), name=MARKER)
    trace["resourceSpans"][0]["scopeSpans"].append({"spans": [untagged]})
    assert reconstruct(trace, ledger) == expected
    untagged["traceId"] = TRACE
    report = reconstruct(trace, ledger)
    assert report["verdict"] == "inconclusive" and report["issues"]
    assert_private(json.dumps(report))


@pytest.mark.parametrize("scope,code", [(0, 2), (1, 1)])
def test_conflicting_otel_status_cannot_prove_a_duplicate(scope, code):
    trace, ledger = records()
    trace["resourceSpans"][0]["scopeSpans"][scope]["spans"][0]["status"]["code"] = code
    report = reconstruct(trace, ledger)
    assert report["verdict"] == "inconclusive" and report["issues"]
    assert_private(json.dumps(report))


def test_alias_like_receipt_cannot_spoof_the_observed_credit():
    trace, ledger = records()
    ledger["commits"][0]["at_ms"] = 75
    ledger["commits"][1]["receipt"] = "R-1"
    trace["resourceSpans"][0]["scopeSpans"][0]["spans"][0]["attributes"][-1]["value"] = {
        "stringValue": "R-1"}
    report = reconstruct(trace, ledger)
    assert report["verdict"] == "duplicate"
    assert report["commits"][0]["receipt"] == "R-1"
    assert report["attempts"][1]["receipt"] == report["commits"][1]["receipt"] == "R-2"
    assert_private(json.dumps(report))


def test_handoff_exports_only_a_reproducible_exact_incident(tmp_path, capsys):
    from evidence_lab.handoff import verify

    trace, ledger = records()
    args = [save(tmp_path / "trace.json", trace), save(tmp_path / "service.json", ledger)]
    file = tmp_path / "handoff.json"
    assert main(["handoff", *args, "-o", str(file)]) == 0
    raw = file.read_text(encoding="utf-8")
    assert_private(raw)
    incident = verify(json.loads(raw))
    assert incident["report"]["matched"] == 1
    assert incident["report"]["first_ms"] == incident["report"]["last_ms"] == 321
    assert incident["report"]["strategies"]["original"]["failed"] == 1
    # A duplicate with a post before the timeout is observable, but cannot be
    # handed to the retry-first service model without revising the evidence.
    ledger["commits"][0]["at_ms"] = 75
    save(tmp_path / "service.json", ledger)
    assert main(["check", *args]) == 1
    refused = tmp_path / "refused.json"
    assert main(["handoff", *args, "-o", str(refused)]) == 2
    assert not refused.exists()
    out, err = capsys.readouterr()
    assert_private(out + err)
