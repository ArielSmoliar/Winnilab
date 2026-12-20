"""File profiles are data-only and retain the boundary between replies and writes."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys

import pytest

from evidence_lab.incident import read
from evidence_lab.incident_cli import main
from evidence_lab.studio import import_incident
from evidence_lab.studio_replay import regression, status
from winnilab import bundle

HERE = Path(__file__).resolve().parents[1] / "examples"
LEDGER = HERE / "studio/ledger.json"
EXAMPLES = HERE / "providers"


@pytest.fixture(params=("langsmith", "langfuse"))
def sample(request):
    name = request.param
    export = read(EXAMPLES / f"{name}.json")
    rows = export.get("runs", export.get("data"))
    spans = sorted(rows, key=lambda r: r["id"])
    return name, export, spans


def test_equivalent_histories_even_with_reordered_exports():
    expected = read(EXAMPLES / "report.json")
    ledger = read(LEDGER)
    history = []
    for name, key in (("langsmith", "runs"), ("langfuse", "data")):
        data = read(EXAMPLES / f"{name}.json")
        inputs = deepcopy((data, ledger))
        result = regression(data, ledger, provider=name)
        assert (data, ledger) == inputs
        assert result["observed"] == expected["operations"][0]
        assert result["first_dispute"]["event"] == "timeout-1"
        assert result["first_change"] == "commit-2"
        assert status(result, "baseline") == 1 and status(result, "repair") == 0
        assert [p["attempt"] for p in result["baseline"]["ledger"]] == [3, 1]
        assert [(r["kind"], r["at_ms"]) for r in result["timeline"]] == [
            ("send", 0), ("timeout", 50), ("send", 50), ("timeout", 100),
            ("send", 100), ("commit", 110), ("success", 110), ("commit", 560),
            ("late-reply", 580)]
        assert result["baseline"]["events"][-1]["receipt"] == "R-2"
        assert result["repair"]["events"][-1]["receipt"] == "R-1"
        assert result["repair"]["events"][-1]["source"] == "simulation"
        data[key].reverse()
        assert import_incident(data, ledger, provider=name) == expected
        history.append(bundle.canonical(result))
    assert history[0] == history[1]


def test_late_receipt_alone_establishes_no_write(sample):
    name, data, _ = sample
    result = regression(data, provider=name)
    assert result["observed"]["commits"] == []
    assert result["observed"]["attempts"][-1]["receipt"] == "R-1"
    assert result["observed"]["attempts"][0]["late_reply"]["receipt"] == "R-2"
    assert result["observed"]["verdict"] == "inconclusive"
    assert result["repair"] is None and status(result, "baseline") == 3


@pytest.mark.parametrize("gap", ["trace", "span", "parent", "count", "app", "operation",
                                 "attempt", "duplicate", "wrong-operation", "wrong-trace"])
def test_no_fallback_join_by_time_amount_or_position(sample, gap):
    name, data, (root, group, first, second, final) = sample
    trace = "traceId" if name == "langfuse" else "trace_id"
    parents = "parentObservationId" if name == "langfuse" else "parent_run_ids"
    if gap == "trace":
        first.pop(trace)
    elif gap == "span":
        final.pop("id")
    elif gap == "parent":
        second.pop(parents)
    elif gap == "count":
        root["metadata"]["wl_attempt_count"] = 4
    elif gap == "app":
        root["metadata"].pop("wl_application_id")
    elif gap == "operation":
        root["metadata"].pop("wl_operation_id")
    elif gap == "attempt":
        first["metadata"].pop("wl_attempt_id")
    elif gap == "duplicate":
        second["metadata"]["wl_attempt_id"] = first["metadata"]["wl_attempt_id"]
    elif gap == "wrong-operation":
        second["metadata"]["wl_operation_id"] = "request-13"
    elif gap == "wrong-trace":
        group[trace] = "different"
    ledger = read(LEDGER)
    ledger["operations"][1]["commits"][0]["attempt_id"] = "unlinked-0"
    op, = import_incident(data, ledger, provider=name)["operations"]
    assert op["verdict"] == "inconclusive" and op["issues"]
    assert op["commits"] == []


@pytest.mark.parametrize("bad", ["missing", "mismatch", "premature", "outside"])
def test_disputed_late_reply_never_becomes_a_confirmed_write(sample, bad):
    name, data, (_, _, first, _, _) = sample
    if bad == "missing":
        first["metadata"].pop("wl_receipt")
    elif bad == "mismatch":
        first["metadata"]["wl_receipt"] = "booking-61"
    else:
        first["end_time" if name == "langsmith" else "endTime"] = (
            "2026-01-01T00:00:00.550Z" if bad == "premature" else "2026-01-01T00:00:00.601Z")
    op, = import_incident(data, read(LEDGER), provider=name)["operations"]
    assert op["verdict"] == "inconclusive"
    assert any("late acknowledgement" in s for s in op["issues"])


def test_utc_normalization_and_cycle_handling(sample):
    name, data, (_, group, _, _, final) = sample
    start = "start_time" if name == "langsmith" else "startTime"
    final[start] = "2026-01-01T02:00:00.100+02:00"
    assert import_incident(data, read(LEDGER), provider=name) == read(EXAMPLES / "report.json")
    final[start] = "2026-01-01T00:00:00.100001Z"
    with pytest.raises(ValueError, match="milliseconds"):
        import_incident(data, provider=name)
    if name == "langsmith":
        group["parent_run_ids"] = [final["id"]]
    else:
        group["parentObservationId"] = final["id"]
    with pytest.raises(ValueError, match="Cyclic"):
        import_incident(data, provider=name)


def test_incomplete_page_and_ancestor_chain():
    data = read(EXAMPLES / "langfuse.json")
    data["meta"]["cursor"] = "more"
    with pytest.raises(ValueError, match="pages"):
        import_incident(data, provider="langfuse")
    data = read(EXAMPLES / "langsmith.json")
    data["runs"][-1]["parent_run_ids"].pop(0)
    op, = import_incident(data, read(LEDGER), provider="langsmith")["operations"]
    assert op["verdict"] == "inconclusive"


def test_allowlist_including_diagnostics_and_checkpoint_queue(sample, tmp_path, capsys):
    name, data, (root, _, first, _, _) = sample
    secret = "https://private.example/trace?id=CANARY"
    for row in (root, first):
        row.update(input=secret, outputs={"prompt": secret}, api_key=secret, url=secret,
                   headers={"authorization": secret}, name=secret, error=secret)
        row["metadata"].update(user=secret, wl_policy_id=secret)
    path, out = tmp_path / "trace.json", tmp_path / "export.json"
    path.write_text(json.dumps(data))
    for command in ("import", "fork"):
        assert main([command, "--provider", name, str(path), str(LEDGER)]) == 0
    assert main(["fork", "--provider", name, str(path), str(LEDGER), "-o", str(out)]) == 0
    assert secret.encode() not in out.read_bytes()
    path.write_text(json.dumps(dict(data, format=secret)))
    assert main(["import", "--provider", name, str(path)]) == 2
    first["metadata"]["wl_timeout_ms"] = secret
    path.write_text(json.dumps(data))
    assert main(["fork", "--provider", name, str(path)]) == 2
    with pytest.raises(SystemExit) as rejected:
        main(["import", "--provider", name, "--m13", str(path)])
    assert rejected.value.code == 2
    captured = capsys.readouterr()
    assert secret not in captured.out + captured.err
    assert "Unsupported export" in captured.err and "--provider" in captured.err


def test_cli_round_trip_without_sdks_or_network(sample, tmp_path):
    name, _, _ = sample
    script = """
import sys
def deny(event, args):
    if event.startswith(("socket.", "subprocess.")):
        raise AssertionError(event)
    if event == "import" and args[0].split(".")[0] in ("langsmith","langfuse"):
        raise AssertionError("provider dependency")
sys.addaudithook(deny)
from evidence_lab.incident_cli import main
provider, path, ledger, fork = sys.argv[1:]
args = ["--provider", provider, path, ledger]
if main(["fork", *args, "-o", fork]) or main(["replay", fork, *args]):
    raise SystemExit("round trip failed")
"""
    subprocess.run([sys.executable, "-B", "-c", script, name, EXAMPLES / f"{name}.json",
                    LEDGER, tmp_path / "fork.json"], timeout=20, check=True)


@pytest.mark.parametrize("problem", [
    "missing-group-start", "bad-root-end", "reversed-group", "fractional-group",
    "invalid-offset", "reversed-root",
])
def test_invalid_provider_timing_cannot_verify_a_repair(sample, problem, tmp_path, capsys):
    name, data, (root, group, _, _, final) = sample
    start, end = ("start_time", "end_time") if name == "langsmith" else ("startTime", "endTime")
    trace, fork = tmp_path / "trace.json", tmp_path / "fork.json"
    trace.write_bytes(bundle.canonical(data))
    args = ["--provider", name, str(trace), str(LEDGER)]
    assert main(["fork", *args, "-o", str(fork)]) == 0
    capsys.readouterr()
    if problem == "missing-group-start":
        del group[start]
    elif problem == "bad-root-end":
        root[end] = "CANARY-private-end"
    elif problem == "reversed-group":
        group[end] = root[start]
    elif problem == "fractional-group":
        group[start] = "2026-01-01T00:00:00.050001Z"
    elif problem == "invalid-offset":
        # fromisoformat normalizes +00:60 to +01:00, masking malformed evidence.
        final[end] = "2026-01-01T01:00:00.110+00:60"
    elif problem == "reversed-root":
        root[end] = "2025-12-31T23:59:59.999Z"
    trace.write_bytes(bundle.canonical(data))
    assert main(["import", *args]) == 2
    assert main(["replay", str(fork), *args]) == 2
    out = tmp_path / "result"
    assert main(["feedback", str(fork), *args, "--out-dir", str(out)]) == 2
    row = read(out / "result.json")
    assert row["verdict"] == row["replay_fidelity"] == "invalid"
    assert row["fault_activated"] is None
    captured = capsys.readouterr()
    assert "CANARY" not in captured.out + captured.err
    assert all(b"CANARY" not in path.read_bytes() for path in out.iterdir())


def test_async_child_can_finish_after_parent(sample):
    name, data, (root, group, _, _, _) = sample
    end = "end_time" if name == "langsmith" else "endTime"
    root[end] = "2026-01-01T00:00:00.110Z"
    group[end] = "2026-01-01T02:00:00.100+02:00"
    assert import_incident(data, read(LEDGER), provider=name) == read(EXAMPLES / "report.json")
