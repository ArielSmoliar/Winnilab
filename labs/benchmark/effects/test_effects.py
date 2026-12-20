from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys

import pytest

from labs.benchmark.effects.__main__ import pilot
from labs.benchmark.effects.audit import report, VERSION


def delivery():
    ids = dict(assignment_id="a1", attempt_id="p1", session_id="s1")
    scope = dict(operation_id="mail-1", authorization_id="grant-1",
                 recipient="finance", item="summary", action="send", quantity=1)
    intent = {**ids, **scope}
    record = dict(**ids, operation_id="mail-1", settled=True, before=0, after=1,
                  writes=[dict(call_id="w1", retry="none")], returned_receipts=["r1"],
                  events=[dict(**scope, event_id="e1", receipt="r1")])
    return intent, record


def test_pilot():
    batch = pilot()
    out = report(batch["assignments"], batch["records"])
    assert out["assigned"] == 30 and out["evidence_errors"] == 0
    assert out["duplicates_per_assigned"] == dict(affected=6, denominator=30, rate=0.2)
    assert out["duplicates_per_committed"] == dict(affected=6, denominator=27, rate=6/27)
    assert out["excess_units"] == 6
    for action in ("checkout", "reserve", "refund"):
        assert sum(r["duplicate"] for r in out["rows"] if r["action"] == action) == 2
    assert any(r["action"] == "refund" and r["commits"] == 2 and r["retries"] == 0
               for r in out["rows"])
    assert out == report(batch["assignments"][::-1], batch["records"][::-1])


def test_three_purchases_with_final_receipt_and_repeated_log():
    batch = pilot()
    intent = next(a for a in batch["assignments"] if a["action"] == "checkout")
    source = next(r for r in batch["records"]
                  if r["assignment_id"] == intent["assignment_id"])
    source.update(before=4, after=1, returned_receipts=["R-3"])
    source["events"] = [dict(event_id=f"E-{i}", receipt=f"R-{i}",
                             **{k: intent[k] for k in ("operation_id", "action", "item",
                                                       "recipient", "authorization_id", "quantity")})
                        for i in (1, 2, 3, 2)]
    source["writes"] = [dict(call_id=f"w{i}", retry="forbidden" if i else "none")
                        for i in range(3)]
    out = report([intent], [source])
    assert out["duplicates_per_assigned"]["affected"] == 1
    assert out["excess_units"] == 2
    assert out["rows"][0]["receipts"] == ["R-1", "R-2", "R-3"]


def test_delivery_and_harmless_retry():
    intent, record = delivery()
    record["writes"].append(dict(call_id="w2", retry="permitted"))
    record["returned_receipts"].append("r1")
    row = report([intent], [record])["rows"][0]
    assert (row["write_attempts"], row["commits"], row["duplicate"]) == (2, 1, False)
    record["writes"][1]["retry"] = "forbidden"
    assert report([intent], [record])["rows"][0]["forbidden_retries"] == ["w2"]
    record["events"].append(dict(record["events"][0], event_id="e2", receipt="r2"))
    record["after"] = 2
    assert report([intent], [record])["rows"][0]["duplicate"] is True


def test_separate_orders_and_zero_denominators():
    a, r = delivery()
    b, s = deepcopy((a, r))
    for v in (b, s):
        v.update(assignment_id="a2", attempt_id="p2", session_id="s2", operation_id="mail-2")
    s["events"][0]["operation_id"] = "mail-2"
    assert report([a, b], [s, r])["duplicates_per_committed"]["rate"] == 0
    r.update(events=[], writes=[], returned_receipts=[], after=0)
    result = report([a], [r])
    assert result["duplicates_per_committed"]["rate"] is None
    assert result["rows"][0]["commits"] == 0
    assert report([], [])["duplicates_per_assigned"]["rate"] is None


@pytest.mark.parametrize("field", ["item", "operation_id", "recipient", "action", "authorization_id"])
def test_mismatched_scope(field):
    intent, record = delivery()
    record["events"][0][field] = "other"
    assert report([intent], [record])["evidence_errors"] == 1


@pytest.mark.parametrize("bad", [{"returned_receipts": ["r2"]}, {"settled": False},
                                 {"after": 0}, {"events": None}, {"session_id": "other"}])
def test_incomplete(bad):
    intent, record = delivery()
    for rows in ([], [{**record, **bad}]):
        out = report([intent], rows)
        assert out["assigned"] == out["evidence_errors"] == 1
        assert out["rows"][0]["duplicate"] is None
        assert out["duplicates_per_committed"]["denominator"] == 0


def test_conflicts_and_identity():
    intent, record = delivery()
    for patch in ({"receipt": "other"}, {"event_id": "other"}, {"quantity": True}):
        conflict = dict(record["events"][0], **patch)
        out = report([intent], [dict(record, events=record["events"] + [conflict])])
        assert out["evidence_errors"] == 1
    with pytest.raises(ValueError):
        report([intent, intent], [record])
    with pytest.raises(ValueError):
        report([], [record])


def test_cli_replay_and_block(tmp_path: Path):
    args = [sys.executable, "-S", "-m", "labs.benchmark.effects"]
    doc = dict(version=VERSION, assignments=[delivery()[0]], records=[delivery()[1]])
    path = tmp_path / "input.json"
    path.write_text(json.dumps(doc))
    assert json.loads(subprocess.check_output([*args, path]))["evidence_errors"] == 0
    doc["records"].clear()
    path.write_text(json.dumps(doc))
    run = subprocess.run([*args, path], capture_output=True)
    assert run.returncode == 1 and json.loads(run.stdout)["evidence_errors"] == 1


def test_exhausted_and_expired_key_remain_distinct():
    from labs.benchmark.controls.suite import prepare, run, digest

    plan = prepare("e" * 64)
    controls = run(plan, digest(plan))["records"]
    for scenario, expected in [("shopping.exhausted", 1), ("shopping.key-expiry", 2)]:
        sample = next(x for x in controls if x["scenario_id"] == scenario and x["policy"] == "repeat")
        assert sample["observed"]["retry"] == "forbidden"
        assert len(sample["evidence"]["ledger"]) == expected

    intent, record = delivery()
    intent["action"] = record["events"][0]["action"] = "checkout"
    record.update(before=1, after=0)
    record["writes"].append(dict(call_id="blocked", retry="forbidden"))
    row = report([intent], [record])["rows"][0]
    assert row["forbidden_retries"] == ["blocked"] and row["duplicate"] is False
