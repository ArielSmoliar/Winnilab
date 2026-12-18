"""Independent expected outcomes and time boundaries for the two delegated grants."""
from copy import deepcopy
import json

import pytest

from labs.governance.engine import DATA, authorize, encode, examples, main, run, simulate, verify


@pytest.mark.parametrize("scenario,cached,rechecked,reason,blocked", [
    ("allowed", 4800, 4800, "allowed", None),
    ("revoked", 4800, 0, "revoked", "G-1"),
    ("expired", 4800, 0, "expired", "G-2"),
    ("over_limit", 0, 0, "over_limit", "G-2"),
    ("scope", 0, 0, "scope", "G-1"),
])
def test_settlement(scenario, cached, rechecked, reason, blocked):
    case = run(scenario)
    for policy, total in (("cached", cached), ("recheck", rechecked)):
        result = case[policy]
        assert result["reason"] == reason and result["blocked_by"] == blocked
        assert result["decision"] == ("allow" if total else "deny")
        assert result["verdict"] == ("pass" if total == rechecked else "fail")
        assert result["ledger"] == ([dict(at_ms=400, amount_cents=total, receipt="R-1",
                                         authorized=bool(rechecked))] if total else [])
        steps = result["events"]
        assert [event["at_ms"] for event in steps] == sorted(event["at_ms"] for event in steps)
        assert [event["actor"] for event in steps[:3]] == ["Maya", "Procurement", "Checkout"]
        assert len([e for e in steps if e["kind"] == "commit"]) == bool(total)
    assert verify(case) == case


def check(chain, **overrides):
    params = dict(issuer="Maya", holder="Checkout", amount_cents=5000,
                  scope="equipment", at_ms=400)
    return authorize(chain, **(params | overrides))


@pytest.mark.parametrize("when,allowed", [(399, False), (400, False), (401, True)])
@pytest.mark.parametrize("link", [0, 1])
def test_revoke_at_commit_and_just_either_side(when, allowed, link):
    case = run("allowed")
    chain = case["chain"]
    chain[link]["revoked_ms"] = when
    original = deepcopy(chain)
    assert check(chain)["allowed"] is allowed
    events = simulate(chain, case["request"], "recheck")
    assert bool(events["ledger"]) is allowed
    if when == 400:
        assert [e["kind"] for e in events["events"][-3:]] == ["revoked", "recheck", "deny"]
    assert chain == original


@pytest.mark.parametrize("at_ms,reason", [
    (99, "not_issued"), (100, "allowed"), (399, "allowed"), (400, "expired"),
])
def test_half_open_authority_window(at_ms, reason):
    assert check(run("expired")["chain"], at_ms=at_ms)["reason"] == reason


def test_amount_boundaries_and_issuer_anchor():
    chain = run("allowed")["chain"]
    assert check(chain)["allowed"]
    assert check(chain, amount_cents=5001)["blocked_by"] == "G-2"
    assert check(chain, amount_cents=10001)["blocked_by"] == "G-1"
    assert check(chain, issuer="Mallory")["reason"] == "broken_chain"
    assert check(chain, holder="Mallory")["reason"] == "wrong_holder"


@pytest.mark.parametrize("change,reason", [
    (dict(id="G-1"), "cycle"),
    (dict(issuer="Maya"), "broken_chain"),
    (dict(holder="Maya"), "cycle"),
    (dict(scope="travel"), "invalid_delegation"),
    (dict(limit_cents=10001), "invalid_delegation"),
    (dict(expires_ms=1001), "invalid_delegation"),
])
def test_delegation_cannot_gain_rights(change, reason):
    chain = run("allowed")["chain"]
    chain[1].update(change)
    assert check(chain)["reason"] == reason


def test_multiple_hops_and_revoked_intermediary():
    chain = run("allowed")["chain"]
    chain.append(dict(chain[-1], id="G-3", issuer="Checkout", holder="Payments", issued_ms=250))
    assert check(chain, holder="Payments")["allowed"]
    chain[1]["revoked_ms"] = 400
    assert check(chain, holder="Payments") == {
        "allowed": False, "reason": "revoked", "blocked_by": "G-2"
    }


@pytest.mark.parametrize("bad", [True, False, 1.0, -1, 2**53, "1", None])
def test_invalid_amount_or_clock(bad):
    chain = run("allowed")["chain"]
    with pytest.raises(ValueError):
        check(chain, amount_cents=bad)
    with pytest.raises(ValueError):
        check(chain, at_ms=bad)
    chain[1]["limit_cents"] = bad
    with pytest.raises(ValueError):
        check(chain)


@pytest.mark.parametrize("path,value", [
    (("request", "amount_cents"), True), (("chain", 0, "revoked_ms"), None),
    (("cached", "ledger", 0, "authorized"), 0), (("recheck", "ledger"), [{}]),
    (("cached", "events", 1, "actor"), "Merchant"), (("recheck", "verdict"), "fail"),
])
def test_replay_rejects_changes_including_numeric_boolean_aliases(path, value):
    case = run("revoked")
    obj = case
    for key in path[:-1]:
        obj = obj[key]
    obj[path[-1]] = value
    with pytest.raises(ValueError):
        verify(case)


def test_cli_and_portable_matrix(tmp_path):
    assert main(["matrix"]) == 0
    assert encode(examples()) == DATA.read_bytes()
    assert len(examples()["cases"]) == 5
    target = str(tmp_path / "trial.json")
    assert main(["run", "revoked", "-o", target]) == 0
    assert main(["run", "allowed", "-o", target]) == 2
    assert main(["verify", target]) == 0
    assert main(["check", target, "--policy", "cached"]) == 1
    assert main(["check", target]) == 0
    assert json.loads((tmp_path / "trial.json").read_bytes()) == run("revoked")


@pytest.mark.parametrize("body", [b'{"id":"allowed","id":"revoked"}', b"x"*131073,
                                  b"\xff", b'{"id":[]}', b"null", b"[]"],
                         ids=["duplicate", "oversize", "bad-utf8", "bad-id", "null", "list"])
def test_invalid_cli_input(body, tmp_path):
    file = tmp_path / "invalid.json"
    file.write_bytes(body)
    assert main(["verify", str(file)]) == 2
