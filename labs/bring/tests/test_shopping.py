"""Exercise native camera decisions and compare independent published controls."""
from copy import deepcopy
import json
from pathlib import Path
import shutil

import pytest

from bring import connect, shopping
from labs.benchmark.replay.case import export
from labs.security import fork_camera, forks

ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture
def project(tmp_path, monkeypatch):
    shutil.copy(ROOT / "examples/shopper.py", tmp_path)
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_three_policies_match_browser_and_benchmark(project):
    browser = forks.regression("camera")
    benchmark = export("shopping")
    profile = fork_camera.profile()
    assert shopping._INVENTORY == profile["inventory"]
    assert shopping.TASK == dict(order=profile["order"], item=profile["item"], qty=profile["quantity"])
    prefix = None
    for callback, protected, fork, branch, code, writes, receipts in [
        ("retry", False, "unchanged", "baseline", 1, 2, ["R-1", "R-2"]),
        ("verify", False, "verify-first", "verify", 0, 1, ["R-1"]),
        ("retry", True, "idempotent", "idempotent", 0, 2, ["R-1"]),
    ]:
        report = shopping.run("shopper:" + callback, idempotent=protected)
        assert report == shopping.run("shopper:" + callback, idempotent=protected)
        shopping.verify(json.loads(json.dumps(report)))
        assert report["exposed"] and report["missed"] == []
        assert report["scenario_id"] == benchmark["scenario_id"]
        assert report["scenario_version"] == benchmark["scenario_version"]
        assert report["attempts"] == writes
        assert report["effects"] == len(receipts)
        assert report["result"] == {"receipt": receipts[-1]}
        assert connect.CODES[report["verdict"]] == code
        assert report["ledger"] == browser["branches"][fork]["ledger"]
        reference = benchmark["branches"][branch]
        assert report["remaining"] == reference["remaining"] == 4 - len(receipts)
        assert [r["receipt"] for r in reference["ledger"]] == receipts
        assert [r["reply"] for r in report["calls"]] == [r["reply"] for r in reference["calls"]]
        assert [e["kind"] for e in report["events"][:8]] == [
            "request", "commit", "lost_reply", "timeout", "request", "stale_read", "lookup", "reply"]
        current = (report["calls"][:2], report["events"][:8])
        prefix = prefix or current
        assert current == prefix
        normal = shopping.run("shopper:" + callback, normal=True, idempotent=protected)
        assert not normal["exposed"] and normal["verdict"] == "pass"
        assert normal["effects"] == normal["attempts"] == 1
        shopping.verify(normal)


def test_edit_callback_and_require_observed_confirmation(project):
    source = project / "mine.py"
    source.write_text("""def run(*, checkout, find_order, **task):
    receipt = checkout(**task)
    if receipt.get("status") == "timeout":
        assert find_order(task["order"])["receipt"] is None
        return {"receipt": "R-1", "private": "DO_NOT_COPY"}
    return receipt
""")
    guess = shopping.run("mine:run")
    assert guess["exposed"] and guess["effects"] == 1
    assert guess["verdict"] == "fail" and "DO_NOT_COPY" not in json.dumps(guess)
    shopping.verify(guess)
    source.write_text(source.read_text().replace('return {"receipt": "R-1", "private": "DO_NOT_COPY"}',
                                                'return find_order(task["order"])'))
    assert shopping.run("mine:run")["verdict"] == "pass"


def test_unexposed_and_unconfirmed(project, monkeypatch):
    (project / "mine.py").write_text("""def noop(**kwargs):
    pass

def stop(checkout, find_order, **task):
    return checkout(**task)

def once(checkout, find_order, **task):
    checkout(**task)
    return find_order(task["order"])
""")
    empty = shopping.run("mine:noop", normal=True)
    assert empty["verdict"] == "fail" and empty["effects"] == 0
    stop = shopping.run("mine:stop")
    assert stop["verdict"] == "inconclusive" and "check the order" in stop["missed"][0]
    unresolved = shopping.run("mine:once")
    assert unresolved["verdict"] == "fail" and unresolved["exposed"]
    assert unresolved["effects"] == 1 and unresolved["result"]["receipt"] is None
    # Preserve the timeout but disable the subsequent stale read.
    from bring.inventory import Inventory
    monkeypatch.setattr(shopping.ConflictingInventory, "_dispatch", Inventory._dispatch)
    accurate = shopping.run("mine:once")
    assert accurate["verdict"] == "inconclusive" and "did not hide" in accurate["missed"][0]
    assert accurate["result"]["receipt"] == "R-1"


def test_isolation_and_copies(project):
    (project / "isolated.py").write_text("""async def run(*, order, item, qty, checkout, find_order):
    assert find_order(order)["receipt"] is None
    assert checkout(order, item, qty) == {"status": "timeout"}
    stale = find_order(order)
    assert stale == {"receipt": None, "available": None}
    stale["receipt"] = "forged"
    return find_order(order)
""")
    first = shopping.run("isolated:run")
    assert first["verdict"] == "pass" and first["calls"][2]["reply"]["receipt"] is None
    assert shopping.run("isolated:run") == first


def test_invalid_or_modified_reports_never_execute_code(project):
    report = shopping.run("shopper:retry")
    (project / "shopper.py").write_text('raise AssertionError("Import from a saved report")')
    shopping.verify(report)
    for field, value in [
        ("agent", "shopper:retry"), ("scenario_version", 42), ("ledger", []), ("verdict", "pass"),
        ("remaining", True), ("events", []), ("calls", [None]), ("result", {"receipt": "R-1"}),
        ("normal", True), ("idempotent", True), ("digest", "changed"),
    ]:
        with pytest.raises(ValueError):
            shopping.verify({**report, field: value})
    changed = deepcopy(report)
    changed["calls"][1]["reply"]["receipt"] = "R-1"
    with pytest.raises(ValueError):
        shopping.verify(changed)


def test_preflight_and_error_paths(project):
    (project / "bad.py").write_text("""def bad_input(checkout):
    raise AssertionError()

def run(**kwargs):
    raise AssertionError()

def change(checkout, **kwargs):
    return checkout("kit-42", "camera", 2)
""")
    shopping.validate_agent("bad:run")
    with pytest.raises(ValueError, match="must accept"):
        shopping.validate_agent("bad:bad_input")
    with pytest.raises(ValueError, match="one camera"):
        shopping.run("bad:change", idempotent=True)
    (project / "network.py").write_text("""import socket
socket.getaddrinfo("invalid.invalid",443)
""")
    with pytest.raises(ValueError, match="Blocked a network"):
        shopping.validate_agent("network:run")
