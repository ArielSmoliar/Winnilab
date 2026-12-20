"""Exercise the offline CLI and the explicit LangSmith delivery boundary."""
import json
from pathlib import Path
from uuid import UUID
from xml.etree import ElementTree as ET

import pytest

from evidence_lab import feedback
from evidence_lab import langsmith_feedback as destination
from evidence_lab.incident import read
from evidence_lab.incident_cli import main

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
D = EXAMPLES / "studio"
REPORT, TRACE, LEDGER = (D / f"{k}.json" for k in ("regression", "trace", "ledger"))
CANARY = "private.example/DONT-LOG"


@pytest.mark.parametrize("case,code,node,reason", [
    ("repair", 0, None, "one-confirmed-effect"),
    ("baseline", 1, "failure", "duplicate-effect"),
    ("invalid", 2, "error", "invalid-or-changed-evidence"),
    ("incomplete", 3, "skipped", "unresolved-service-evidence"),
    ("control", 3, "skipped", "required-fault-missed"),
])
def test_json_xml_and_exit_are_consistent(tmp_path, capsys, case, code, node, reason):
    args = [str(TRACE), str(LEDGER)]
    report = tmp_path / "case.json"
    if case == "invalid":
        report.write_text(json.dumps({"verdict": "pass", CANARY: "<xml>"}))
    else:
        if case == "incomplete":
            args.pop()
        if case == "control":
            args.extend(["--operation", "operation-2"])
        assert main(["fork", *args, "-o", str(report)]) == 0
    capsys.readouterr()
    out = tmp_path / "output"
    branch = "baseline" if case == "baseline" else "repair"
    command = ["feedback", str(report), *args, "--branch", branch, "--out-dir", str(out)]
    assert main(command) == code
    captured = capsys.readouterr()
    row = read(out / "result.json")
    assert json.loads(captured.out) == row
    assert row["exit_code"] == code and row["reason"] == reason
    assert row["verdict"] == ("pass", "fail", "invalid", "inconclusive")[code]
    assert row["branch"] == branch and row["format"] == "winnilab-studio-result/1"
    assert row["local_evidence"] == "evidence.json"
    assert row["evidence_sha256"] == feedback._hash(read(out / row["local_evidence"]))
    if case in ("baseline", "repair"):
        assert row["replay_fidelity"] == "verified"
        assert row["source_ref"].startswith("op-")
        assert row["first_disputed_event"] == "timeout-1" and row["fault_activated"] is True
    if case == "control":
        assert row["replay_fidelity"] == "verified" and row["fault_activated"] is False
    suite = ET.parse(out / "junit.xml").getroot()
    assert suite.attrib["tests"] == "1"
    assert [c.tag for c in suite.find("testcase")] == ([node] if node else [])
    assert [int(suite.get(attr)) for attr in ("failures", "errors", "skipped")] == [
        int(node == tag) for tag in ("failure", "error", "skipped")]
    props = {p.get("name"): p.get("value") for p in suite.find("properties")}
    assert props.keys() == row.keys()
    for key, value in row.items():
        assert props[key] == (value if isinstance(value, str) else json.dumps(value))
    assert CANARY not in captured.out + captured.err
    before = {p: p.read_bytes() for p in out.iterdir()}
    assert all(CANARY.encode() not in data for data in before.values())
    assert main(command) == 2
    assert before == {p: p.read_bytes() for p in out.iterdir()}


@pytest.fixture
def delivery(tmp_path, monkeypatch):
    dest = tmp_path / "run"
    monkeypatch.setattr(destination, "HTTPSConnection",
                        lambda *a, **kw: pytest.fail("default workflow reached a remote service"))
    feedback.export(dest, REPORT, TRACE, LEDGER)
    return dest, dict(destination="https://api.smith.langchain.com", api_key=CANARY,
                      run_id=UUID(int=1), session_id=UUID(int=2))


def test_delivery_needs_explicit_approved_destination_and_fresh_evidence(delivery):
    out, opts = delivery
    for changes in (dict(destination=""), dict(destination="https://private.example"),
                    dict(api_key=""), dict(run_id=None), dict(session_id=None)):
        with pytest.raises(ValueError):
            destination.deliver(out, TRACE, LEDGER, **(opts | changes))
    with pytest.raises(ValueError, match="stale"):
        destination.deliver(out, TRACE, LEDGER, **opts, branch="baseline")
    path = out / "result.json"
    path.write_text(json.dumps(dict(read(path), verdict="fail")))
    with pytest.raises(ValueError, match="stale"):
        destination.deliver(out, TRACE, LEDGER, **opts)


def test_create_readback_repeat_conflict_and_lost_response(delivery, monkeypatch, capsys):
    out, opts = delivery
    records, writes = {}, []

    def server(method, path, key, payload=None):
        assert key == CANARY
        if method == "GET":
            return records.get(path)
        assert method == "POST" and path == "/feedback"
        assert set(payload) == {"session_id", "id", "run_id", "key", "value", "comment",
                                "trace_id", "feedback_source", "extend_trace_retention"}
        assert payload["trace_id"] == payload["run_id"]
        assert payload["feedback_source"] == {"type": "api", "metadata": {}}
        assert not payload["extend_trace_retention"]
        assert CANARY not in json.dumps(payload)
        writes.append(payload)
        records["/feedback/" + payload["id"]] = payload
        if len(writes) == 1:
            raise TimeoutError(CANARY)

    before = {p: p.read_bytes() for p in out.iterdir()}
    monkeypatch.setattr(destination, "_request", server)
    with pytest.raises(ValueError, match="unconfirmed") as failure:
        destination.deliver(out, TRACE, LEDGER, **opts)
    assert CANARY not in str(failure.value)
    assert destination.deliver(out, TRACE, LEDGER, **opts) == "unchanged"
    assert len(writes) == 1
    writes[0]["value"] = "fail"
    with pytest.raises(ValueError, match="differs"):
        destination.deliver(out, TRACE, LEDGER, **opts)
    assert len(writes) == 1
    opts["run_id"] = UUID(int=7)
    assert destination.deliver(out, TRACE, LEDGER, **opts) == "created"
    assert destination.deliver(out, TRACE, LEDGER, **opts) == "unchanged"
    assert len(writes) == 2 and writes[0]["id"] != writes[1]["id"]
    assert before == {p: p.read_bytes() for p in out.iterdir()}
    log = capsys.readouterr()
    assert CANARY not in log.out + log.err


@pytest.mark.parametrize("http_status", [301, 401, 403, 429, 500])
def test_transport_errors_do_not_submit_or_modify_results(delivery, monkeypatch, http_status):
    out, opts = delivery
    calls = []

    class Server:
        status = http_status

        def __init__(self, host, timeout):
            assert host == "api.smith.langchain.com" and timeout == 10

        def request(self, method, path, body, headers):
            calls.append(method)
            assert headers["x-api-key"] == CANARY

        def getresponse(self):
            return self

        def close(self):
            calls.append("close")

    monkeypatch.setattr(destination, "HTTPSConnection", Server)
    with pytest.raises(ValueError, match="unconfirmed"):
        destination.deliver(out, TRACE, LEDGER, **opts)
    assert calls == ["GET", "close"]
    assert feedback.checked_result(out, TRACE, LEDGER)["verdict"] == "pass"


def test_legacy_and_provider_attachments(tmp_path):
    for source in ("incident", "langsmith", "langfuse"):
        m13 = source == "incident"
        trace = EXAMPLES / "incident/trace.json" if m13 else EXAMPLES / f"providers/{source}.json"
        ledger = EXAMPLES / "incident/ledger.json" if m13 else LEDGER
        flags = ["--m13"] if m13 else ["--provider", source]
        report, out = tmp_path / (source + ".json"), tmp_path / source
        args = [*flags, str(trace), str(ledger)]
        assert main(["fork", *args, "-o", str(report)]) == 0
        assert main(["feedback", str(report), *args, "--out-dir", str(out)]) == 0
        row = read(out / "result.json")
        assert row["scenario"] == ("late-commit-cents" if m13 else "late-commit-seats")
        assert row["first_disputed_event"] == "timeout-1"
