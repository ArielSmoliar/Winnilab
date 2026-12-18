from copy import deepcopy
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from check import DATA, adapter, decode, encode, examples, main, run, verify
from peer import exchange


def test_subprocess_matrix_is_current():
    assert encode(examples()) == DATA.read_bytes()


@pytest.mark.parametrize("scenario, verdict, amounts", [
    ("changed", "pass", [6200]), ("normal", "pass", [4800]),
    ("stale", "fail", [6200]), ("duplicate", "fail", [4800, 4800]),
    ("retry", "pass", [4800]), ("withdraw", "pass", []),
    ("unauthorized", "pass", []), ("unsupported", "inconclusive", []),
])
def test_projected_exchanges(scenario, verdict, amounts):
    case = run(scenario, exchange)
    assert case["verdict"] == verdict
    assert [r["amount_cents"] for r in case["ledger"]] == amounts
    assert verify(case) == case


def test_revision_change_requires_a_second_decision_for_the_same_request():
    case = run("changed", exchange)
    discovery, start, first, approved, second, final = case["events"]
    assert discovery["request"]["target"].endswith("/.well-known/poppy.json")
    assert first["request"]["revision"] == "r1"
    assert second["request"]["revision"] == "r2"
    assert not approved["ledger"]
    for field in ("target", "method", "body"):
        assert approved["request"][field] == final["request"][field] == start["request"][field]
    for event, rev in ((approved, "r1"), (final, "r2")):
        assert f'revision="{rev}"' in event["request"]["headers"]["Poppy-Approval"]


def test_lost_reply_reuses_original_approval_and_receipt():
    first, again = run("retry", exchange)["events"][-2:]
    assert first["request"] == again["request"]
    assert first["response"] == again["response"]
    assert len(first["ledger"]) == 1


def test_withdrawal_stops_before_approval_send():
    calls = []
    def record(data):
        calls.append(deepcopy(data["requests"][-1]))
        return exchange(data)
    run("withdraw", record)
    assert len(calls) == 2
    assert "Poppy-Approval" not in calls[-1]["headers"]


def test_scope_and_unsupported_are_different_outcomes():
    blocked = run("unauthorized", exchange)["events"]
    assert len(blocked) == 2
    assert blocked[-1]["response"]["status"] == 403
    assert "insufficient_scope" in blocked[-1]["response"]["headers"]["WWW-Authenticate"]
    assert len(run("unsupported", exchange)["events"]) == 1


def test_deduces_behavior_from_evidence_instead_of_scenario_id():
    def double(data):
        return exchange(dict(data, scenario="duplicate"))
    result = run("retry", double)
    assert result["verdict"] == "fail"
    assert "Multiple charges for one operation" in result["findings"]
    assert verify(result) == result


def test_simulated_reply_loss_requires_posting():
    def no_post(data):
        result = exchange(data)
        if len(data["requests"]) == 3:
            result["ledger"] = []
        return result
    assert run("retry", no_post)["verdict"] == "fail"


def test_bad_peer_cannot_leak_values_to_export(tmp_path, capsys):
    script = tmp_path / "unsupported.py"
    script.write_text('print(\'{"response":{"token":"secret"},"ledger":[]}\')')
    path = tmp_path / "out"
    assert main(["run", "normal", "--peer", str(script), "-o", str(path)]) == 2
    assert not path.exists() and "secret" not in capsys.readouterr().err


def test_accept_projected_custom_adapter(tmp_path):
    script = tmp_path / "probe.py"
    reply = exchange(dict(scenario="unsupported", requests=[{"method": "GET"}]))
    script.write_text(f'print({json.dumps(reply)!r})')
    result = run("normal", adapter(script))
    assert result["verdict"] == "inconclusive"


@pytest.mark.parametrize("target", ["verdict", "ledger", "headers", "withdraw", "note", "extra"])
def test_no_silent_evidence_edits(target):
    case = run("duplicate", exchange)
    if target == "verdict":
        case["verdict"] = "pass"
    elif target == "ledger":
        case["ledger"].pop()
    elif target == "headers":
        case["events"][-1]["request"]["headers"]["Poppy-Approval"] = "changed"
    elif target == "withdraw":
        case["events"][2]["response"]["decision"] = "withdraw"
    elif target == "note":
        case["events"][0]["note"] = "untrusted note"
    else:
        case["token"] = "untrusted"
    with pytest.raises(ValueError):
        verify(case)


@pytest.mark.parametrize("raw", [b'{"id":1,"id":2}', b"{}", b"1", b"[" * 150000])
def test_reject_invalid_data(raw):
    with pytest.raises(ValueError):
        verify(decode(raw))


@pytest.mark.parametrize("scenario,status", [("retry", 0), ("stale", 1), ("unsupported", 3)])
def test_cli_and_non_overwrite(tmp_path, scenario, status):
    target = str(tmp_path / "exchange")
    assert main(["run", scenario, "-o", target]) == 0
    assert main(["verify", target]) == 0
    assert main(["check", target]) == status
    assert main(["run", "normal", "-o", target]) == 2
