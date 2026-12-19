"""Check the camera form with a delayed transport and no external requests."""
import json
import os
from pathlib import Path

import pytest

pw = pytest.importorskip("playwright.sync_api")
SITE = Path(__file__).resolve().parents[1] / "site"
ROOT = "https://arielsmoliar.github.io/Winnilab/"


@pytest.fixture
def camera():
    # Use the real controls and script with only the fields the receipt needs.
    branches = {}
    for choice in ("unchanged", "verify-first", "idempotent"):
        duplicate = choice == "unchanged"
        branches[choice] = {
            "result": {"verdict": "fail" if duplicate else "pass"},
            "ledger": [{"receipt": f"R-{i}", "quantity": 1} for i in range(1, 3 if duplicate else 2)],
        }
    template = (SITE / "first.html").read_text(encoding="utf-8")
    html = template.replace("{{feedback-api}}", ROOT + "mock")
    html = html.replace("{{first-runs}}", json.dumps({"branches": branches}))
    with pw.sync_playwright() as client:
        browser = client.chromium.launch(executable_path=os.getenv("WINNILAB_CHROMIUM"))
        page = browser.new_page()
        page.set_default_timeout(5000)
        page.route("**/*", lambda route: route.abort())
        page.route(ROOT, lambda route: route.fulfill(content_type="text/html", body=html))
        page.route(ROOT + "first.js", lambda route: route.fulfill(path=SITE / "first.js"))
        page.goto(ROOT)
        yield page
        browser.close()


# Regression: ISSUE-001 — changing decisions during a send changed the retry payload.
# Found by /qa on 2026-12-19
# Report: .gstack/qa-reports/qa-report-winnilab-2026-12-19.md
@pytest.mark.parametrize("edit", [False, True])
def test_delayed_feedback_keeps_its_choice_until_edited(camera, edit):
    requests = []
    camera.route(ROOT + "mock", lambda route: requests.append(route))
    camera.click('[data-policy="unchanged"]')
    camera.fill("#feedback-note", "Two receipts")
    with camera.expect_request(ROOT + "mock"):
        camera.click("#send-note")
    camera.click('[data-policy="verify-first"]')
    assert camera.inner_text("#feedback-choice") == "Buy again"
    with camera.expect_download() as saved:
        camera.click("#save-notes")
    assert "Buy again" in saved.value.path().read_text(encoding="utf-8")
    requests[0].fulfill(status=503, json={"received": False})
    pw.expect(camera.locator("#send-note")).to_be_enabled()
    assert camera.input_value("#feedback-note") == "Two receipts"
    if edit:
        camera.fill("#feedback-note", "Checking worked")
    with camera.expect_request(ROOT + "mock"):
        camera.click("#send-note")
    pw.expect(camera.locator("#send-status")).to_contain_text("Sending")
    first, retry = [r.request.post_data_json for r in requests]
    assert first["choice"] == "unchanged"
    if edit:
        assert retry["id"] != first["id"]
        assert retry["choice"] == "verify-first"
        assert retry["note"] == "Checking worked"
    else:
        assert retry == first
    requests[1].fulfill(status=201, json={"received": True})
    pw.expect(camera.locator("#feedback-note")).to_have_value("")
    assert camera.inner_text("#feedback-choice") == "Check the order again"


# Regression: ISSUE-003 — a pressed toggle announced the opposite protection state.
# Found by /qa on 2026-12-19
# Report: .gstack/qa-reports/qa-report-winnilab-2026-12-19.md
def test_keyboard_replay_announces_the_next_action_and_current_state(camera):
    camera.locator('[data-policy="verify-first"]').press("Enter")
    retry = camera.locator("#store-fix")
    pw.expect(retry).to_have_accessible_name("Buy again with duplicate protection")
    assert retry.get_attribute("aria-pressed") is None
    retry.press("Space")
    pw.expect(retry).to_have_accessible_name("Buy again without duplicate protection")
    assert camera.inner_text("#perspective") == "Duplicate protection on"
    assert camera.inner_text("#store-total") == "1 camera bought"
    camera.reload()
    pw.expect(retry).to_have_accessible_name("Buy again without duplicate protection")
    retry.press("Enter")
    pw.expect(retry).to_have_accessible_name("Buy again with duplicate protection")
    assert camera.inner_text("#store-total") == "2 cameras bought"
    assert camera.inner_text("#perspective") == "Duplicate protection off"
    assert camera.inner_text("#feedback-choice") == "Buy again"
