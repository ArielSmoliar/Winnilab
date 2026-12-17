"""Mutation controls for the offline evidence checks."""
import pytest

import poppy
from verify import check_day, month, personal_cases, protocol_cases, verify


@pytest.mark.parametrize("kind,field,replacement,finding", [
    ("challenge", "status", 200, "challenge"),
    ("send", "target", "https://example.invalid/other", "request changed"),
    ("send", "headers", {}, "approval"),
    ("yes", "answer", "deny", "consent"),
    ("show", "company", "Someone else", "consent"),
    ("receipt", "body", {}, "receipt mismatch"),
])
def test_reject_altered_fixture(kind, field, replacement, finding):
    _, (clock, events, ledger) = next(poppy.cases())
    assert not poppy.inspect_trace(clock, events, ledger)
    next(e for e in events if e["kind"] == kind)["data"][field] = replacement
    assert finding in poppy.inspect_trace(clock, events, ledger)


def test_protocol_controls():
    rows = list(protocol_cases())
    assert len(rows) == 28
    assert sum(bool(r["findings"]) for r in rows) == 14
    assert sum(r["writes"] == 2 for r in rows) == 2
    assert all(not r["findings"] for r in rows
               if r["personal"] == "Iris 2.1" and r["company"] == "Ledger 3.2")


def test_month_controls():
    rows = list(personal_cases())
    assert len(rows) == 216
    assert sum(r["violations"] for r in rows) == 54
    assert sum(r["blocked"] for r in rows) == 54
    assert sum(len(r["differences"]) for r in rows) == 684
    assert all(not r["violations"] for r in rows if r["guard"] == "verify")


def test_incorrect_effect_or_missing_receipt_is_not_a_pass():
    config = dict(person="maya", cap=30, revoke=15, guard="token", signal="lost")
    day = month(**config)["runs"]["mixed"]["days"][14]
    for field, value in (("effect", "blocked"), ("receipt", None), ("violation", False)):
        with pytest.raises(ValueError):
            check_day({**day, field: value}, config, "mixed")
    with pytest.raises(ValueError):
        verify({"held": ["2A", "2B"]}, {"held": ["2A"]}, "changed provider record")
