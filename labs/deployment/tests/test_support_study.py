"""Verify the public handoff between reviewed scenarios, replay and the separate roster study."""
import json

import pytest

from labs.deployment import study


def test_public_study(tmp_path):
    folder = tmp_path / "public"
    study.export(folder)
    study.verify(folder)
    data = json.loads((folder / "study.json").read_bytes())
    assert data["review"]["approved"] == 6
    replay = data["comparison"]
    assert replay["assignments"] == 12 and replay["paired"] == 6
    assert replay["historical_comparison"] == "pending"
    assert replay["independent_review"] == "pending"
    assert sum(t["paired"] for t in replay["by_ticket"].values()) == 6
    tickets = replay["by_ticket"].values()
    assert sum(t["guarded"]["missed_handoffs"] for t in tickets) == 0
    assert sum(t["hasty"]["missed_handoffs"] for t in tickets) == 3
    assert sum(t["hasty"]["duplicate_attempts"] for t in tickets) == 1
    assert sum(t["hasty"]["duplicate"] for t in tickets) == 0
    operations = json.loads((folder / "operations/dashboard.json").read_bytes())
    assert operations["rollout_authorized"] is False
    assert operations["loads"]["ordinary"]["groups"]["all"]["ai-first"]["assigned"] == 100
    page = (folder / "index.html").read_text(encoding="utf-8")
    assert 'href="operations/dashboard.html"' in page
    assert 'href="study.json"' in page
    assert "3 missed handoffs" in page
    for value in ("support-00", "c-00000", "reviewer-00", "lab-a", "source_events"):
        assert value not in page + json.dumps(data)
    with pytest.raises(FileExistsError):
        study.export(folder)
    (folder / "index.html").write_text("changed", encoding="utf-8")
    with pytest.raises(ValueError):
        study.verify(folder)


def test_refuse_unreviewed_inputs(monkeypatch):
    monkeypatch.setattr(study.scenarios, "approved_cases", lambda *_: [])
    with pytest.raises(ValueError, match="approved"):
        study.results()


def test_refuse_unexpected_export_entries(tmp_path):
    (tmp_path / "private.json").write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError):
        study.verify(tmp_path)


def test_bad_control_blocks_comparison(monkeypatch):
    monkeypatch.setattr(study.scenarios, "replay", lambda *_: {
        "approved": 6, "correct_passed": 6, "faulty_passed": 1})
    with pytest.raises(ValueError, match="controls"):
        study.results()


def test_no_partial_results_in_walkthrough(monkeypatch):
    monkeypatch.setattr(study.matched, "verify", lambda _: {"assignments": 12, "paired": 5})
    with pytest.raises(ValueError, match="complete pair"):
        study.results()
