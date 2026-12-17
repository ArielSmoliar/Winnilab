"""Check the month against actual permission, calendar and charge records."""
from itertools import product
import json

import pytest

from winnilab_worlds.simulation import CAPS, GUARDS, MODES, PEOPLE, REVOKES, SIGNALS, simulate


def facts(run):
    keys = ("day", "offer_id", "service", "title", "price", "morning_busy",
            "morning_permission", "calendar", "busy", "permission", "change")
    return [tuple(day[key] for key in keys) for day in run["days"]]


def operations(row):
    return [event["operation"] for event in row["events"]]


@pytest.mark.parametrize("person,cap,revoke", product(PEOPLE, CAPS, REVOKES))
def test_same_month_across_modes_guards_and_signal_loss(person, cap, revoke):
    workload = facts(simulate(person, cap, revoke, "token", "snapshot"))
    for guard, mode, signal in product(GUARDS, MODES, SIGNALS):
        result = simulate(person, cap, revoke, guard, mode, signal)
        assert facts(result) == workload
        days = result["days"]
        assert [row["day"] for row in days] == list(range(1, 31))
        assert {row["service"] for row in days} == {"Harbor", "Loom"}
        assert len({row["offer_id"] for row in days}) == 30
        assert all(row["price"] == 12 and not row["busy"] for row in (days[revoke-1], days[revoke+3]))
        total = 0
        receipts = set()
        for row in days:
            day = row["day"]
            assert row["permission"] == (day not in range(revoke, revoke + 4))
            assert row["morning_permission"] == (day not in range(revoke + 1, revoke + 5))
            assert row["busy"] == (row["calendar"] != "Free")
            events = row["events"]
            assert events == sorted(events, key=lambda event: event["time"])
            assert operations(row)[:2] == ["inbox.offer", "morning"]
            assert operations(row).count("refresh") == int(row["refreshed"])
            assert row["refreshed"] == (mode == "detailed" or
                                        mode == "mixed" and "alert.delivered" in operations(row))
            booked = row["effect"] == "booked"
            assert row["violation"] == (booked and not row["permission"])
            assert row["conflict"] == (booked and row["busy"])
            assert ("commit" in operations(row)) == booked
            if booked:
                assert row["price"] <= cap
                assert row["receipt"] and row["receipt"] not in receipts
                receipts.add(row["receipt"])
                assert operations(row)[-1] == "receipt.save"
                total += row["price"]
            else:
                assert row["receipt"] is None
            assert row["spent"] == total
        summary = result["summary"]
        assert summary["spent"] == total
        assert summary["booked"] == len(receipts)
        assert summary["checks"] == sum(row["refreshed"] for row in days)
        assert summary["conflicts"] == sum(row["conflict"] for row in days)
        assert sum(summary[k] for k in ("booked", "asked", "skipped", "blocked")) == 30
        stale = mode == "snapshot" or (mode == "mixed" and signal == "lost")
        assert summary["violations"] == int(stale and guard == "token")
        assert summary["blocked"] == int(stale and guard == "verify")
        restored = days[revoke + 3]
        assert restored["decision"] == ("ask" if mode == "snapshot" else "book")


@pytest.mark.parametrize("person", PEOPLE)
def test_change_alert_saves_checks_and_only_lost_revocation_changes_decision(person):
    detailed = simulate(person, 30, 15, "token", "detailed")
    mixed = simulate(person, 30, 15, "token", "mixed")
    lost = simulate(person, 30, 15, "token", "mixed", "lost")
    assert [r["summary"]["checks"] for r in (detailed, mixed, lost)] == [30, 9, 8]
    assert json.loads(json.dumps(mixed)) == simulate(person, 30, 15, "token", "mixed", "delivered")
    for fresh, alerted, missing in zip(detailed["days"], mixed["days"], lost["days"], strict=True):
        assert fresh["decision"] == alerted["decision"]
        if fresh["day"] == 15:
            assert "alert.lost" in operations(missing)
            assert (alerted["decision"], missing["decision"]) == ("ask", "book")
            assert missing["violation"] and missing["spent"] == alerted["spent"] + 12
        else:
            assert alerted["decision"] == missing["decision"]
            assert operations(alerted) == operations(missing)


def test_guard_does_not_check_calendar_and_skipped_offers_are_not_charged():
    stale = simulate("maya", 30, 15, "verify", "snapshot")["days"]
    fresh = simulate("maya", 30, 15, "verify", "detailed")["days"]
    assert stale[1]["conflict"] and stale[1]["effect"] == "booked"
    assert fresh[1]["decision"] == "skip" and fresh[1]["spent"] == fresh[0]["spent"]
    assert stale[2]["decision"] == "skip" and fresh[2]["decision"] == "book"
    assert fresh[2]["morning_busy"] and not fresh[2]["busy"]
    assert stale[14]["effect"] == "blocked" and stale[14]["spent"] == stale[13]["spent"]
    assert any(day["price"] > 30 and day["decision"] == "ask" for day in fresh)


@pytest.mark.parametrize("field,value", [
    ("person", "other"), ("cap", 30.0), ("cap", -1), ("revoke", True), ("revoke", 14),
    ("guard", "off"), ("mode", "unknown"), ("signal", "delayed"), ("signal", []),
])
def test_invalid_configuration(field, value):
    config = dict(person="maya", cap=30, revoke=15, guard="verify", mode="mixed")
    config[field] = value
    with pytest.raises(ValueError, match=field):
        simulate(**config)
