from copy import deepcopy
from pathlib import Path

import pytest

from regression import archive, check, replay, reproduce
from regression.cli import main
from regression.gate import grid
from regression.handlers import HANDLERS
from winnilab import bundle

LAB = Path(__file__).resolve().parents[1]
CASE = bundle._read(LAB / "refund.json")
OBSERVED = bundle._read(LAB / "observed.json")


def test_custom_handler_is_actually_executed():
    calls = []

    def retry(client, request_id, amount_cents):
        calls.append((request_id, amount_cents))
        try:
            return client.refund(request_id)
        except TimeoutError:
            client.wait_until(375)
            return client.lookup()

    result = check(CASE, retry)
    assert result["status"] == "pass" and result["returned_ms"] == 375
    assert calls == [("refund-482", 4800)]


def test_unchanged_control_and_independent_records():
    baseline = reproduce(CASE, HANDLERS["original"], OBSERVED)
    assert baseline["status"] == "fail"
    assert check(CASE, HANDLERS["reconcile"])["status"] == "pass"
    assert check(CASE, HANDLERS["original"]) == baseline
    with pytest.raises(ValueError, match=r"observed.ledger\[1\].at_ms"):
        evidence = deepcopy(OBSERVED)
        evidence["ledger"][1]["at_ms"] += 1
        reproduce(CASE, HANDLERS["original"], evidence)


def test_exact_history_and_business_gate_are_separate(monkeypatch):
    saved = archive(CASE, "original")
    import regression.gate as gate
    real_run = gate.run

    def renamed(*args):
        result = real_run(*args)
        result["events"][0]["detail"] = "Changed description"
        return result

    monkeypatch.setattr(gate, "run", renamed)
    with pytest.raises(ValueError, match=r"archive.result.events\[0\].detail"):
        replay(saved)
    assert check(CASE, HANDLERS["reconcile"])["status"] == "pass"
    assert check(CASE, HANDLERS["original"])["status"] == "fail"


def test_capture_replay_extract_and_gate(tmp_path, capsys):
    output = tmp_path / "archive.json"
    casefile = tmp_path / "case.json"
    capture = ["capture", str(LAB / "refund.json"), "--observed", str(LAB / "observed.json"), "-o", str(output)]
    assert main(capture) == 0
    assert main(capture) == 2
    assert main(["replay", str(output), "--extract", str(casefile)]) == 0
    assert bundle._read(casefile) == CASE
    assert main(["check", str(casefile), "--handler", "original"]) == 1
    assert main(["check", str(output), "--handler", "shared"]) == 1
    capsys.readouterr()
    assert main(["check", str(casefile), "--handler", "reconcile", "--json"]) == 0
    assert bundle.decode(capsys.readouterr().out.encode())["status"] == "pass"


@pytest.mark.parametrize("change", ["forged", "loader", "extra", "bool", "amount"])
def test_reject_corruption_before_export(tmp_path, change):
    saved = archive(CASE, "original")
    if change == "forged":
        saved["result"]["status"] = "pass"
    elif change == "loader":
        saved["handler"] = "another_module:run"
    elif change == "extra":
        saved["unused"] = "data"
    elif change == "bool":
        saved["result"]["events"][0]["at_ms"] = False
    else:
        saved["case"]["amount_cents"] += 1
    path = tmp_path / "bad.json"
    path.write_bytes(bundle.canonical(saved))
    assert main(["check", str(path), "--handler", "reconcile"]) == 2
    extracted = tmp_path / "case.json"
    assert main(["replay", str(path), "--extract", str(extracted)]) == 2
    assert not extracted.exists()


@pytest.mark.parametrize("raw", [b"null", b"[]", b'{"id":1,"id":2}', b'{"result":true}', b'{"id":3.14}'])
def test_malformed_input(tmp_path, raw):
    path = tmp_path / "case.json"
    path.write_bytes(raw)
    assert main(["check", str(path), "--handler", "shared"]) == 2


def test_grid_and_limit():
    assert len({bundle.canonical(case) for case in grid()}) == 14
    assert check(dict(CASE, arrival_ms=450), HANDLERS["reconcile"])["status"] == "pass"
    assert check(dict(CASE, arrival_ms=560), HANDLERS["reconcile"])["status"] == "fail"
