"""Differential checks for repeated complete, trusted simulations."""
from copy import deepcopy
import json

import pytest

from winnilab import bundle
from winnilab.explain import explain
from winnilab.series import explain_series


def sample(key="job"):
    job = dict(key=key, actor="clerk", action="return", by=7, expect={"books": [1]},
               witness="shelf", role="inventory",
               grant=dict(id="G", issuer="librarian", holder="clerk", actions=["return"],
                          start=1, end=8))
    effect = dict(id="receipt-" + key, key=key, operation="move", actor="clerk", at=1,
                  action="return", payload={"books": [1]})
    proof = dict(receipt=effect["id"], operation="move", role="inventory", actor="shelf",
                 status="confirmed")
    return job, [(effect, proof)]


def compare(jobs, variants):
    before = deepcopy((jobs, variants))
    result = explain_series(jobs, variants, trusted=True)
    assert len(result) == len(variants)
    for snapshot, variant in zip(result, variants):
        expected = explain([dict(j, receipts=p) for j, p in zip(jobs, variant)], trusted=True)
        assert snapshot.verdict == expected["verdict"]
        assert bundle.canonical(json.loads(snapshot.encoded)) == bundle.canonical(expected)
    assert before == (jobs, variants)
    return result


def test_reuse_is_typed_and_local():
    job, pairs = sample()
    wrong = deepcopy(pairs)
    wrong[0][0]["payload"]["books"][0] = True
    snapshots = compare([job], [[pairs], [deepcopy(pairs)], [wrong], [[]]])
    assert snapshots[0] is snapshots[1]
    assert [s.verdict for s in snapshots] == ["pass", "pass", "fail", "fail"]
    pairs[0][0]["payload"].clear()
    job["grant"]["issuer"] = "other"
    assert compare([job], [[pairs]])[0].verdict == "fail"
    old = json.loads(snapshots[0].encoded)["jobs"][0]
    assert old["grant"]["issuer"] == "librarian"
    assert old["receipts"][0]["effect"]["payload"] == {"books": [1]}


@pytest.mark.parametrize("change", [
    lambda j, e, p: j.update(grant=None),
    lambda j, e, p: e.update(at=8),
    lambda j, e, p: e.update(actor="stranger"),
    lambda j, e, p: e.update(action="other"),
    lambda j, e, p: p.update(status="denied"),
    lambda j, e, p: p.update(operation="another"),
    lambda j, e, p: p.update(role="unknown"),
    lambda j, e, p: p.update(actor="self"),
])
def test_policy(change):
    job, pairs = sample()
    change(job, *pairs[0])
    compare([job], [[pairs], [[(pairs[0][0], None)]], [deepcopy(pairs)]])


def test_duplicate_and_reused_operation():
    job, pairs = sample()
    second, other = sample("second")
    extra = deepcopy(pairs)
    extra[0][0]["id"] = extra[0][1]["receipt"] = "another"
    results = compare([job, second], [[pairs, other], [pairs+extra, other]])
    assert [s.verdict for s in results] == ["inconclusive", "fail"]


@pytest.mark.parametrize("change", [
    lambda j, e, p: j["grant"].update(issuer=""),
    lambda j, e, p: j["grant"].update(end=1),
    lambda j, e, p: e.update(key="other"),
    lambda j, e, p: p.update(receipt="other"),
    lambda j, e, p: p.update(status="unknown"),
    lambda j, e, p: e.update(at=True),
    lambda j, e, p: e.update(payload={"books": [1.0]}),
])
def test_invalid_after_valid(change):
    job, pairs = sample()
    bad = deepcopy(pairs)
    change(job, *bad[0])
    with pytest.raises(bundle.ContractError):
        explain_series([job], [[pairs], [bad]], trusted=True)


def test_trust_shape_and_limits(monkeypatch):
    job, pairs = sample()
    with pytest.raises(bundle.ContractError):
        explain_series([job], [[pairs]])
    for jobs, variants in [([job], [[]]), ([job, job], [[pairs, pairs]]), ([job], [[pairs*2]])]:
        with pytest.raises(bundle.ContractError):
            explain_series(jobs, variants, trusted=True)
    monkeypatch.setattr(bundle, "MAX_BYTES", 100)
    with pytest.raises(bundle.ContractError):
        explain_series([job], [[pairs]], trusted=True)
