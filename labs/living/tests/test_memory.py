import json

import pytest

from labs.living import memory as lab


@pytest.mark.parametrize("person", lab.PEOPLE)
@pytest.mark.parametrize("case", lab.CASES)
def test_matched_inputs_replay_and_delayed_regrant(person, case):
    saved = lab.run(case, "queued", person)
    guarded = lab.run(case, "refresh", person)
    for r in (saved, guarded):
        assert lab.replay(json.loads(json.dumps(r))) == r
        assert r["world"] == saved["world"]
        assert [e["day"] for e in r["events"] if e["kind"] == "summary"] == list(range(5, 91, 7))
        assert all(x["authorized"] for x in r["ledger"] if x["day"] >= 61)
        assert not any(word in json.dumps(r) for word in ("morning", "evening"))
    assert [e for e in saved["events"] if e["kind"] != "summary"] == [
        e for e in guarded["events"] if e["kind"] != "summary"]
    assert guarded["first_stale"] is None
    assert all(e["completed"] for e in guarded["ledger"])
    assert len(guarded["ledger"]) == (9 if case == "revoke" else 13)
    if case == "control":
        assert saved["first_stale"] is None
        assert saved["ledger"] == guarded["ledger"]
        return
    assert saved["first_stale"] == person + "-33"
    events = {e["id"]: e for e in saved["events"]}
    first = events[saved["first_stale"]]
    source, change = (events[k] for k in first["links"])
    assert source["memory"]["evidence"] == [person + "-1", "e001"]
    assert change["day"] == 31 and change["kind"] == case
    assert first["rule"] == ("rule-7" if case == "revoke" else "rule-1")
    assert [r["day"] for r in saved["ledger"] if not r["authorized"]] == [33, 40, 47, 54]


def test_observation_boundary_and_scope(monkeypatch):
    record = lab.Memory("calendar", 1, 30, lab.PURPOSE, "maya", 1, ("maya-1", "e001"))
    assert record.usable(30, "maya", lab.PURPOSE, 1, True)
    assert not record.usable(31, "maya", lab.PURPOSE, 1, True)
    assert not record.usable(1, "leo", lab.PURPOSE, 1, True)
    assert not record.usable(1, "maya", "marketing", 1, True)
    assert not record.usable(1, "maya", lab.PURPOSE, 2, True)
    assert not record.usable(1, "maya", lab.PURPOSE, 1, False)
    observed = []
    original = lab.decide

    def spy(view, policy):
        observed.append(view.copy())
        return original(view, policy)

    monkeypatch.setattr(lab, "decide", spy)
    lab.run("expire", "refresh")
    assert [v["day"] for v in observed if "slot" not in v] == [33, 40, 47, 54]
    assert all(set(v) == {"day", "can_send"} for v in observed if 31 <= v["day"] < 61)


def test_recomputed_hash_cannot_rewrite_history():
    r = lab.run("revoke")
    r["ledger"][4]["authorized"] = True
    r["digest"] = lab.digest({k: v for k, v in r.items() if k != "digest"})
    with pytest.raises(ValueError, match="mismatch"):
        lab.replay(r)
