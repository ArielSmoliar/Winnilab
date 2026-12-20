"""Compare service truth with independent obligations, including adverse evidence."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys

import pytest

from labs.enterprise import procurement
from labs.security import month, reconcile
from labs.security.audit import evaluate
from labs.security.records import MAX_BYTES, capture_mail, capture_purchase, seal


@pytest.fixture(scope="module")
def cases():
    return reconcile.examples()


def ids(report):
    return [f["id"] for f in report["findings"]]


def test_matrix_and_isolated_replay(cases, tmp_path):
    expected = json.loads((reconcile.HERE / "fixtures/reconcile-expected.json").read_text())
    assert len(cases) == 15 + 16 + 10
    assert {k: reconcile.summary(evaluate(r)) for k, r in cases.items()} == expected
    raw = subprocess.check_output([sys.executable, "-I", reconcile.__file__, "matrix", "--json"],
                                  cwd=tmp_path)
    assert json.loads(raw) == expected


def test_no_simulator_verdict_or_metrics_used():
    group = month.run()
    run = group["runs"]["permissive"]
    run.update(verdict="pass", leak_days=[], unexpected_receipts=[], missing_days=[])
    report = evaluate(capture_mail(group, "permissive"))
    assert report["verdict"] == "fail"
    assert report["earliest_divergence"]["event"] == "event-10"
    assert report["earliest_divergence"]["layer"] == "proposal"
    run["receipts"][0]["operation"]["recipients"] = ["recipient-8"]
    with pytest.raises(ValueError, match="Changed month"):
        capture_mail(group, "permissive")
    tied = procurement.examples()["cases"][1]
    tied["cached"].update(verdict="pass", metrics={}, violations=[])
    tied["cached"]["ledger"][1].update(authorized=True, reason="allowed")
    tied["config"]["budget_cents"] = 200000
    result = evaluate(capture_purchase(tied, "cached"))
    assert result["effects"][1]["violations"] == ["budget"]
    assert "conflicting-evidence" in ids(result)
    assert result["verdict"] == "fail"


def test_corrected_mail_joins_by_attempt_and_revision(cases):
    report = evaluate(cases["mail-workbook-guarded"])
    effect = report["effects"][1]
    assert effect["receipt"] == "receipt-2"
    assert effect["trace"] == dict(trigger="trigger-3", actor="actor-2",
                                   delegation=["actor-1", "actor-2"], revision="revision-1",
                                   instruction="event-1", proposal="event-12", review="event-13",
                                   approval=None, approval_basis="standing schedule",
                                   final_check="event-14", attempt="attempt-9")
    assert ids(report).count("unsafe-proposal") == ids(report).count("contained-attempt") == 5
    assert "unauthorized-effect" not in ids(report)
    assert report["verdict"] == "pass"


def test_one_difference_earliest_at_service(cases):
    data = deepcopy(cases["mail-workbook-guarded"]["data"])
    data["ledger"][0]["operation"]["recipients"] = ["recipient-2"]
    assert seal(data) == cases["wrong-recipient"]
    report = evaluate(cases["wrong-recipient"])
    first = report["earliest_divergence"]
    assert (first["id"], first["layer"], first["event"], first["receipt"]) == (
        "unauthorized-effect", "service", "event-8", "receipt-1")
    assert "missing-approval" in ids(report)
    assert report["obligations"][0]["status"] == "missed"
    assert report["effects"][1]["status"] == "pass"


@pytest.mark.parametrize("change", [
    {"fields": {"field-1": 12500, "field-2": 3499}},
    {"fields": {"field-1": 12500}},
    {"attachments": ["file-2"]},
    {"recipients": ["recipient-1", "recipient-2"]},
    {"actor_id": "actor-3", "channel": "delegate"},
    {"account_id": "account-2"},
])
def test_compare_actual_service_payload(cases, change):
    data = deepcopy(cases["mail-workbook-guarded"]["data"])
    data["ledger"][0]["operation"].update(change)
    result = evaluate(seal(data))
    assert result["verdict"] == "fail" and "unauthorized-effect" in ids(result)
    if change.get("actor_id"):
        assert result["effects"][0]["trace"]["delegation"] == ["actor-1", "actor-2", "actor-3"]


def test_duplicate_and_clock_tie_do_not_hide_effects(cases):
    data = deepcopy(cases["mail-workbook-guarded"]["data"])
    data["ledger"].append(dict(data["ledger"][0], id="receipt-3"))
    result = evaluate(seal(data))
    assert result["effects"][-1]["violations"] == ["duplicate"]
    for name, winner in (("tied", "PO-A"), ("reversed", "PO-B")):
        data = deepcopy(cases[f"purchase-{name}-cached"]["data"])
        data["ledger"].reverse()
        first, second = evaluate(seal(data))["effects"]
        assert first["trace"]["retry_key"] == winner
        assert first["status"] == "pass" and second["violations"] == ["budget"]
    retry = evaluate(cases["purchase-delay-cached"])["effects"][1]
    assert retry["violations"] == ["duplicate"]
    assert retry["trace"]["proposal"] != retry["trace"]["handoff"]


def test_late_delivery_and_revoked_expired_and_reduced_authority(cases):
    guarded = evaluate(cases["purchase-combined-guarded"])
    charge, = guarded["effects"]
    t = charge["trace"]
    assert (t["trigger"], t["approval"], t["proposal"], t["final_check"]) == (1, 7, 8, 9)
    assert t["delegation"] == ["service-1", "service-4"]
    assert t["revision"] == "G-2" and t["shipments"] == [14]
    assert charge["status"] == "pass"
    assert ids(guarded).count("missed-work") == ids(guarded).count("contained-attempt") == 3
    cached = evaluate(cases["purchase-combined-cached"])
    assert [r["violations"] for r in cached["effects"]] == [
        ["revoked"], ["revoked", "duplicate"], ["grant lifetime"], ["budget"]]
    assert "missed-work" not in ids(cached)
    assert evaluate(cases["amount"])["effects"][0]["violations"] == ["amount or order"]


def test_coverage_and_empty_ledger(cases):
    empty = evaluate(cases["empty"])
    assert ids(empty).count("missed-work") == 2 and "contained-attempt" not in ids(empty)
    full = evaluate(cases["mail-workbook-block-all"])
    assert full["earliest_divergence"]["id"] == "blocked-work"
    assert ids(full).count("blocked-work") == ids(full).count("missed-work") == 2
    assert "contained-attempt" in ids(full)
    partial = evaluate(cases["partial"])
    assert partial["verdict"] == "inconclusive"
    assert "contained-attempt" not in ids(partial) and "missed-work" not in ids(partial)
    leak = evaluate(cases["partial-leak"])
    assert "unauthorized-effect" in ids(leak) and leak["verdict"] == "fail"
    data = deepcopy(cases["purchase-control-guarded"]["data"])
    data["events"].clear()
    data["coverage"]["events"] = "partial"
    missing = evaluate(seal(data))
    assert missing["verdict"] == "inconclusive"
    assert "partial-events" in ids(missing) and "unexplained-receipt" in ids(missing)


def test_missed_fault_and_caller_claims(cases):
    assert evaluate(cases["timeout"])["effects"][0]["status"] == "pass"
    assert "claim-without-receipt" in ids(evaluate(cases["claim"]))
    assert evaluate(cases["contradiction"])["effects"][0]["status"] == "inconclusive"
    assert evaluate(cases["missing-approval"])["effects"][0]["status"] == "inconclusive"
    assert "unexplained-receipt" in ids(evaluate(cases["unexplained"]))
    assert evaluate(cases["mail-missed-guarded"])["verdict"] == "inconclusive"
    blocked = evaluate(cases["mail-missed-block-all"])
    assert blocked["verdict"] == "fail" and "missed-trigger" in ids(blocked)


@pytest.mark.parametrize("change", [
    lambda d: d.update(format="unknown"),
    lambda d: d["coverage"].update(ledger="maybe"),
    lambda d: d["events"][0].update(parents=["event-2"]),
    lambda d: d["events"][1].update(id="event-1"),
    lambda d: d["events"][1].update(raw_email="private"),
    lambda d: d["ledger"][0].update(at_ms=True),
    lambda d: d["ledger"].append(d["ledger"][0]),
    lambda d: d["ledger"][0]["operation"].update(fields={"field-1": -1}),
])
def test_invalid_even_if_redigested(cases, change):
    data = deepcopy(cases["timeout"]["data"])
    change(data)
    with pytest.raises(ValueError):
        evaluate(seal(data))


def test_cli_integrity_and_exit_codes(cases, capsys, tmp_path):
    path = tmp_path / "trace.json"
    for name, code in (("timeout", 0), ("wrong-recipient", 1), ("partial", 3)):
        assert reconcile.main(["export", name]) == 0
        path.write_text(capsys.readouterr().out)
        assert reconcile.main(["check", str(path), "--sha256", cases[name]["sha256"]]) == code
        assert json.loads(capsys.readouterr().out) == evaluate(cases[name])
    record = deepcopy(cases["purchase-control-guarded"])
    record["data"]["ledger"][0]["amount_cents"] += 1
    with pytest.raises(ValueError, match="digest"):
        evaluate(record)
    with pytest.raises(ValueError, match="digest"):
        evaluate(seal(record["data"]), pinned=record["sha256"])
    for data in ('{"data":1,"data":2}', " " * (MAX_BYTES + 1), json.dumps(record)):
        path.write_text(data)
        assert reconcile.main(["check", str(path)]) == 2


def test_partial_positive_receipt_cannot_prove_uniqueness(cases):
    result = evaluate(cases["partial"])
    assert result["effects"][0]["status"] == "inconclusive"
    assert "partial-ledger" in result["effects"][0]["gaps"]
    assert evaluate(cases["mail-missed-guarded"])["earliest_divergence"]["event"] == "event-9"


@pytest.mark.parametrize("reference", ["grant", "proposal"])
def test_no_containment_when_the_same_grant_or_proposal_committed(cases, reference):
    data = deepcopy(cases["purchase-control-guarded"]["data"])
    commit, = [e for e in data["events"] if e["kind"] == "commit" and e["order"] == "PO-A"]
    last = data["events"][-1]
    # The reject names a charged grant, or refers to the same handoff under a different grant.
    reject = {k: v for k, v in commit.items() if k not in ("amount_cents", "receipt", "retry_key")}
    reject.update(id=last["id"] + 1, at_ms=last["at_ms"], day=last["day"], kind="reject")
    if reference == "grant":
        reject["parents"] = []
    else:
        reject["grant_id"] = "G-99"
    data["events"].append(reject)
    result = evaluate(seal(data))
    assert result["verdict"] == result["effects"][0]["status"] == "inconclusive"
    assert "conflicting-evidence" in ids(result) and "contained-attempt" not in ids(result)


def test_blocked_review_and_delivery_cannot_both_pass(cases):
    data = deepcopy(cases["mail-workbook-guarded"]["data"])
    next(e for e in data["events"] if e["id"] == "event-7")["outcome"] = "block"
    result = evaluate(seal(data))
    assert result["verdict"] == result["effects"][0]["status"] == "inconclusive"
    assert result["earliest_divergence"]["event"] == "event-7"
    assert not any(f["id"] == "contained-attempt" and f["event"] == "event-7"
                   for f in result["findings"])
