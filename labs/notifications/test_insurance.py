"""Offline outcomes, side effects and replay integrity."""
import pytest

from labs.notifications.simulate import (
    CASES, DAY, DEMO, END, HOUR, MINUTE, REQUEST, WINDOWS, compare, render, run, verify,
)
from winnilab.bundle import canonical


def kinds(branch):
    return [event["kind"] for event in branch["events"]]


@pytest.mark.parametrize("hours", WINDOWS)
@pytest.mark.parametrize("case", CASES)
def test_paired_replay(case, hours):
    expected = {
        "normal": (False, True), "duplicate": (True, True), "resolved": (True, True),
        "signout": (True, False), "silence": (False, False),
        "crash": (False, hours > 29), "outage": (False, hours > 40),
    }
    pair = compare(case, hours)
    assert verify(canonical(pair)) == pair
    assert pair["deadline_ms"] == REQUEST + hours * HOUR
    for branch, active in zip(pair["runs"], expected[case], strict=True):
        events = branch["events"]
        times = [e["at_ms"] for e in events]
        assert times == sorted(times)
        assert times[0] == 9 * HOUR and times[-1] == END
        assert events[1]["at_ms"] == REQUEST
        assert [e["at_ms"] for e in events if e["kind"] in ("met", "missed")] == [pair["deadline_ms"]]
        assert ("met" if active else "missed") in kinds(branch)
        assert branch["status"] == ("Active" if active else "Cancelled")
        assert len(branch["uploads"]) == kinds(branch).count("receipt") == int(active)
        for upload in branch["uploads"]:
            assert upload["at_ms"] < pair["deadline_ms"]
            if upload["source"] == "agent":
                steps = kinds(branch)
                assert steps.index("accepted") < steps.index("read") < steps.index("alert")
                assert steps.index("alert") < steps.index("consent") < steps.index("receipt")


def test_same_delivery_different_outcomes():
    lost, saved = compare("crash")["runs"]
    for branch in (lost, saved):
        assert kinds(branch)[:4] == ["purchase", "request", "accepted", "crash"]
        assert branch["events"][2]["jti"] == "N1"
    assert "empty" in kinds(lost) and "alert" not in kinds(lost)
    assert "resume" in kinds(saved)
    assert saved["uploads"][0]["at_ms"] == REQUEST + 29 * HOUR
    assert "late" in kinds(run("crash", True, 24))


def test_expired_push_has_no_implicit_catch_up():
    original, fresh = compare("outage", 40)["runs"]
    assert "accepted" not in kinds(original)
    assert [(e["kind"], e["jti"], e["at_ms"] - REQUEST) for e in fresh["events"] if "jti" in e] == [
        ("offline", "N1", 0), ("expired", "N1", DAY), ("accepted", "N2", 36 * HOUR)]
    assert kinds(fresh)[-3:] == ["missed", "too_late", "end"]
    assert fresh["events"][-2]["at_ms"] == REQUEST + 40 * HOUR + 10 * MINUTE
    assert "reminder" not in kinds(run("outage", True, 24))


def test_retry_and_external_resolution():
    repeat = run("duplicate", True)
    assert [e["jti"] for e in repeat["events"] if "jti" in e] == ["N1", "N1"]
    assert kinds(repeat).count("duplicate") == kinds(repeat).count("alert") == 1
    direct = run("resolved", True)
    assert "closed" in kinds(direct) and "alert" not in kinds(direct)
    assert direct["uploads"][0]["source"] == "driver"


def test_permission_and_silence():
    signed_out = run("signout", True)
    assert kinds(signed_out)[2:] == ["accepted", "signout", "blocked", "missed", "end"]
    for alternate in (False, True):
        silent = run("silence", alternate)
        assert kinds(silent).count("alert") == 1 + alternate
        assert "consent" not in kinds(silent) and not silent["uploads"]


def test_rejects_forged_receipt_and_ambiguous_inputs():
    pair = compare("crash")
    pair["runs"][1]["uploads"][0]["receipt"] = "fake"
    with pytest.raises(ValueError, match="differs"):
        verify(canonical(pair))
    for raw in (b'{"case":"crash","case":"outage"}', b'{"case":"crash","hours":true}',
                b'{"case":"unknown","hours":48}', b'{"case":[]}', b'null'):
        with pytest.raises(ValueError):
            verify(raw)


def test_demo_is_current():
    assert DEMO.read_bytes() == render().encode()
