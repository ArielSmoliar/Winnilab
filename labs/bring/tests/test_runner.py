"""Regression evidence must survive transfer without trusting client-supplied verdicts."""
import asyncio
import json

import pytest

from bring import runner


@pytest.mark.parametrize("change", [
    {"service": "camera.json"}, {"service": {"url": "http://example.invalid"}},
    {"url": "http://example.invalid"}, {"module": "os"}, {"command": "echo"},
    {"key": ""}, {"key": "\n"}, {"item": "chair"}, {"item": []},
    {"attempt": True}, {"attempt": 0}, {"attempt": 10_001}, {"attempt": 1.0},
    {"fault": "normal", "attempt": 2}, {"fault": "delay"}, {"qty": False},
    {"qty": 0}, {"qty": 5}, {"write": None}, {"read": "checkout"}, {"policy": "retry()"},
])
def test_invalid_case_rejected_before_execution(change, monkeypatch):
    monkeypatch.setattr(runner, "trial", lambda *a, **kw: pytest.fail("runner started"))
    with pytest.raises(ValueError):
        asyncio.run(runner.run(dict(runner.example(), **change)))


def test_validation_discovers_tools_without_starting_service(monkeypatch):
    monkeypatch.setattr(runner, "trial", lambda *a, **kw: pytest.fail("runner started"))
    preview = asyncio.run(runner.execute("validate", {"case": runner.example()}))
    assert preview["valid"] and {t["name"] for t in preview["tools"]} == {"checkout", "find_order"}
    with pytest.raises(ValueError):
        asyncio.run(runner.execute("save", {"case": runner.example(), "path": "client.json"}))


@pytest.mark.parametrize("fault, policy, attempt, expected", [
    ("normal", "retry", 1, "pass"),
    ("lost_reply", "retry", 1, "fail"),
    ("lost_reply", "recover", 1, "pass"),
    ("lost_reply", "retry", 2, "inconclusive"),
    ("stale_read", "retry", 1, "fail"),
    ("stale_read", "recover", 1, "pass"),
    ("stale_read", "recover", 2, "inconclusive"),
])
def test_replay_preserves_evidence_and_verdict(fault, policy, attempt, expected):
    case = dict(runner.example(), fault=fault, policy=policy, attempt=attempt)
    report = asyncio.run(runner.run(case))
    assert report["verdict"] == expected
    assert report["regression"]["verdict"] == expected
    assert report["fired"] == (attempt == 1 and fault != "normal")
    assert len(report["ledger"]) == (2 if expected == "fail" else 1)
    saved = json.loads(json.dumps(report["regression"], sort_keys=True))
    assert asyncio.run(runner.execute("check", {"regression": saved})) == report


def test_custom_service_can_select_tools():
    case = runner.example()
    tools = case["service"]["tools"]
    tools["borrow"] = dict(tools["checkout"], reply={"reference": "receipt"})
    with pytest.raises(ValueError, match="debit"):
        runner.validate(case)
    report = asyncio.run(runner.run(dict(case, write="borrow", read="find_order")))
    assert report["events"][0]["operation"] == "borrow"
    assert report["calls"][2]["reply"]["reference"] == "R-2"


def test_refuse_edited_case_verdict_and_digest():
    case = runner.example()
    saved = asyncio.run(runner.execute("save", {"case": case}))
    for change in (dict(case=dict(case, key="different")), dict(verdict="pass"),
                   dict(digest="0" * 64), dict(format="old"), dict(extra=True)):
        with pytest.raises(ValueError):
            asyncio.run(runner.execute("check", {"regression": dict(saved, **change)}))


def test_cli_exit_codes_and_exclusive_creation(tmp_path, capsys):
    case, saved = tmp_path / "case.json", tmp_path / "regression.json"
    for policy, attempt, code in (("retry", 1, 1), ("recover", 1, 0), ("recover", 2, 3)):
        data = dict(runner.example(), policy=policy, attempt=attempt)
        case.write_text(json.dumps(data))
        assert runner.main(["save", str(case)]) == code
        saved.write_text(capsys.readouterr().out)
        assert runner.main(["check", str(saved)]) == code
        report = json.loads(capsys.readouterr().out)
        assert report["case"] == data
    before = saved.read_bytes()
    assert runner.main(["run", str(case), "--save", str(saved)]) == 2
    assert saved.read_bytes() == before


@pytest.mark.parametrize("bad", [b'{"item":"a","item":"b"}', b"\xff", b" " * (runner.MAX_FILE + 1)])
def test_cli_rejects_malformed_input(tmp_path, bad):
    path = tmp_path / "invalid.json"
    path.write_bytes(bad)
    assert runner.main(["validate", str(path)]) == 2
