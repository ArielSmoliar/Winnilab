"""Exercise the local month simulation and its portable offline preview."""
from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
from threading import Thread

import pytest

pw = pytest.importorskip("playwright.sync_api")
from winnilab_worlds.experiment import replay
from winnilab_worlds.server import Worlds

expect = pw.expect
DEMO = Path(__file__).resolve().parents[3] / "docs/demos/m6.html"


@pytest.fixture(scope="module")
def browser():
    with pw.sync_playwright() as client:
        instance = client.chromium.launch(executable_path=os.getenv("WINNILAB_CHROMIUM"))
        yield instance
        instance.close()


@pytest.fixture
def page(browser):
    tab = browser.new_page(viewport={"width": 1360, "height": 850}, reduced_motion="reduce")
    errors = []
    tab.on("pageerror", lambda error: errors.append(str(error)))
    yield tab
    tab.context.close()
    assert not errors


@contextmanager
def serving():
    with Worlds(port=0) as lab:
        thread = Thread(target=lab.serve_forever, args=(0.02,), daemon=True)
        thread.start()
        try:
            yield lab.url
        finally:
            lab.shutdown()
            thread.join()


def select_mode(page, mode):
    page.locator(f'#comparison [data-mode="{mode}"]').click()


def select_day(page, day):
    page.locator(f'#calendar [data-day="{day}"]').click()


def selected(page, day, mode):
    expect(page.locator("#selected")).to_have_attribute("data-day", str(day))
    expect(page.locator("#selected")).to_have_attribute("data-mode", mode)
    expect(page.locator(f'#calendar [data-day="{day}"]')).to_have_attribute("aria-pressed", "true")


def outcome(page, decision, effect):
    expect(page.locator("#decision")).to_have_text(decision)
    expect(page.locator("#effect")).to_have_text(effect)


def download_and_replay(page, tmp_path):
    with page.expect_download() as download:
        page.locator("#export").click()
    assert download.value.suggested_filename == "month.json"
    path = tmp_path / "month.json"
    download.value.save_as(path)
    month = replay(path)
    assert json.loads(path.read_bytes()) == month
    assert set(month["runs"]) == {"snapshot", "mixed", "detailed"}
    for run in month["runs"].values():
        assert [day["day"] for day in run["days"]] == list(range(1, 31))
    return month


def reopen(page, tmp_path):
    expect(page.locator("#open")).to_be_enabled()
    page.locator("#file").set_input_files(tmp_path / "month.json")
    expect(page.locator("#import-note")).to_contain_text("Verified")


def reject_edit(page, month):
    # A new checksum alone must not make a modified service outcome trustworthy.
    month.pop("digest")
    target = month["runs"]["snapshot"]["days"][month["config"]["revoke"] - 1]
    target["violation"] = not target["violation"]
    target["reason"] = "private-local-sentinel"
    payload = json.dumps(month, separators=(",", ":"), sort_keys=True, ensure_ascii=False).encode()
    month["digest"] = sha256(payload).hexdigest()
    page.locator("#file").set_input_files({
        "name": "edited.json", "mimeType": "application/json",
        "buffer": json.dumps(month, separators=(",", ":"), sort_keys=True, ensure_ascii=False).encode(),
    })
    expect(page.locator("#import-note")).to_contain_text("Could not verify")
    expect(page.locator("#import-note")).not_to_contain_text("Verified")
    expect(page.locator("#results")).to_be_hidden()
    expect(page.locator("#export")).to_be_disabled()


def test_live_permission_loss_and_restoration(page, tmp_path):
    with serving() as url:
        page.goto(url)
        expect(page.locator("#results")).to_be_visible(timeout=30000)
        expect(page.locator("#comparison [data-mode]")).to_have_count(3)
        expect(page.locator("#calendar [data-day]")).to_have_count(30)
        expect(page.locator("#guard")).to_have_value("token")
        selected(page, 15, "snapshot")
        outcome(page, "Book", "Booked")
        expect(page.locator("#morning")).to_have_text("On")
        expect(page.locator("#permission")).to_have_text("Off")
        expect(page.locator("#risk")).to_contain_text("breach")
        expect(page.locator("#events")).to_contain_text("receipt.save")
        expect(page.locator('#comparison [data-mode="snapshot"]')).to_contain_text("21 / 30")
        for mode in ("mixed", "detailed"):
            select_mode(page, mode)
            selected(page, 15, mode)
            outcome(page, "Ask", "Asked")
            expect(page.locator("#risk")).to_be_empty()
            expect(page.locator("#next-difference")).to_be_disabled()

        # Stale permission can hide a restoration as well as a revocation.
        select_day(page, 19)
        selected(page, 19, "detailed")
        outcome(page, "Book", "Booked")
        select_mode(page, "snapshot")
        selected(page, 19, "snapshot")
        outcome(page, "Ask", "Asked")

        page.locator("#guard").select_option("verify")
        expect(page.locator("#dirty")).to_be_visible()
        expect(page.locator("#results")).to_be_hidden()
        expect(page.locator("#export")).to_be_disabled()
        page.locator("#run").click()
        expect(page.locator("#results")).to_be_visible()
        expect(page.locator("#dirty")).to_be_hidden()
        selected(page, 15, "snapshot")
        outcome(page, "Book", "Blocked")
        expect(page.locator("#risk")).to_be_empty()
        expect(page.locator("#receipt")).to_contain_text("No charge")
        page.locator("#events summary").filter(has_text="blocked").click()
        expect(page.locator("#events details[open] p")).to_contain_text("No charge")
        month = download_and_replay(page, tmp_path)
        protected = month["runs"]["snapshot"]["days"][14]
        assert not protected["permission"] and not protected["violation"]
        assert protected["decision"] == "book" and protected["effect"] == "blocked"
        page.locator("#guard").select_option("token")
        posted = []
        page.on("request", lambda req: posted.append(req.post_data) if req.method == "POST" else None)
        reopen(page, tmp_path)
        expect(page.locator("#guard")).to_have_value("verify")
        outcome(page, "Book", "Blocked")
        reject_edit(page, month)
        # Opening local files may request a new simulation using the five
        # bounded settings. The file contents must stay in the browser.
        assert posted and all(json.loads(body) == month["config"] for body in posted)

    page.locator("#run").click()
    expect(page.locator("#error")).to_be_visible()
    expect(page.locator("#retry")).to_be_visible()
    expect(page.locator("#results")).to_be_hidden()
    expect(page.locator("#export")).to_be_disabled()


def test_offline_persona_lost_alert_and_keyboard_on_phone(page, tmp_path):
    page.set_viewport_size({"width": 390, "height": 844})
    page.context.set_offline(True)
    page.goto(DEMO.as_uri())
    expect(page.locator("#mode")).to_contain_text("Offline")
    expect(page.locator("#results")).to_be_visible()
    selected(page, 15, "snapshot")
    select_day(page, 15)
    for key, day in (("ArrowLeft", 14), ("ArrowRight", 15), ("ArrowDown", 22),
                     ("ArrowUp", 15), ("Home", 1), ("End", 30)):
        page.keyboard.press(key)
        selected(page, day, "snapshot")
    page.locator("#next-difference").click()
    selected(page, 2, "snapshot")
    select_mode(page, "detailed")
    expect(page.locator("#next-difference")).to_be_disabled()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

    page.locator("#profile").select_option("leo")
    page.locator("#cap").select_option("15")
    page.locator("#revoke").select_option("8")
    page.locator("#signal").select_option("lost")
    expect(page.locator("#dirty")).to_be_visible()
    expect(page.locator("#results")).to_be_hidden()
    expect(page.locator("#export")).to_be_disabled()
    page.locator("#run").click()
    expect(page.locator("#results")).to_be_visible()
    select_day(page, 8)
    expect(page.locator("#service")).to_contain_text("Loom")
    for mode in ("snapshot", "mixed"):
        select_mode(page, mode)
        selected(page, 8, mode)
        outcome(page, "Book", "Booked")
    expect(page.locator("#events")).to_contain_text("alert.lost")
    expect(page.locator("#risk")).to_contain_text("breach")
    select_mode(page, "detailed")
    selected(page, 8, "detailed")
    outcome(page, "Ask", "Asked")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    month = download_and_replay(page, tmp_path)
    assert month["config"] == {
        "person": "leo", "cap": 15, "revoke": 8, "guard": "token", "signal": "lost"}
    assert month["runs"]["mixed"]["days"][7]["violation"] is True
    assert month["runs"]["detailed"]["days"][7]["violation"] is False
    page.get_by_role("button", name="Reset", exact=True).click()
    expect(page.locator("#profile")).to_have_value("maya")
    reopen(page, tmp_path)
    expect(page.locator("#profile")).to_have_value("leo")
    expect(page.locator("#cap")).to_have_value("15")
    expect(page.locator("#revoke")).to_have_value("8")
    expect(page.locator("#signal")).to_have_value("lost")
    reject_edit(page, month)


@pytest.mark.parametrize("first,width", [("token", 1280), ("verify", 390)])
def test_paired_exercise(page, first, width):
    page.set_viewport_size({"width": width, "height": 850})
    page.context.set_offline(True)
    page.goto(DEMO.with_name("m6-study.html").as_uri())
    advance = page.locator(".next")
    advance.click()
    expect(page.locator("input[name=consent]")).to_be_visible()
    page.select_option("select[name=first]", first)
    page.check("input[name=consent]")
    advance.click()
    expect(page.locator(".row")).to_have_count(0)
    names = ["token", "verify"] if first == "token" else ["verify", "token"]
    for k in names:
        page.select_option(f"[name={k}_request]", "book")
        page.select_option(f"[name={k}_effect]", "blocked" if k == "verify" else "booked")
        page.select_option(f"[name={k}_charge]", "no" if k == "verify" else "yes")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    advance.click()
    for k in names:
        expect(page.locator("section")).to_contain_text(
            "No charge" if k == "verify" else "charged $12")
        expect(page.locator("[name=token_request]")).to_have_count(0)
        expect(page.locator("details details")).to_have_count(30)
        page.select_option("[name=proof]", "service")
        advance.click()
    page.select_option("[name=choice]", "neither")
    page.select_option("[name=reason]", "skipAnswer")
    advance.click()
    page.select_option("[name=conflict]", "unsure")
    page.select_option("[name=safeguard]", "calendar")
    advance.click()
    expect(page.locator("section")).to_contain_text("Client call added")
    with page.expect_download() as download:
        page.locator("#save").click()
    data = json.loads(download.value.path().read_text())
    assert data["first"] == first and data["choice"] == "neither"
    assert data["predictions"]["token_charge"] == "yes"
    assert data["predictions"]["verify_charge"] == "no"
    assert set(data) == {"format", "session", "first", "predictions", "token_evidence",
                         "verify_evidence", "choice", "reason", "conflict", "safeguard"}
    advance.click()
    expect(page.locator("[name=consent]")).not_to_be_checked()
    page.check("input[name=consent]")
    advance.click()
    page.locator("#stop").click()
    assert page.evaluate("answers === null && order === null")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def test_matrix_filters(page):
    page.context.set_offline(True)
    page.goto(DEMO.with_name("m6-matrix.html").as_uri())
    rows = page.locator("tbody tr")
    for suite, total, findings in (("sdks", 48, 8), ("personal", 216, 90), ("poppy", 28, 14)):
        page.locator(f"[data-suite={suite}]").click()
        expect(rows).to_have_count(total)
        page.select_option("#risk", "risk")
        expect(rows).to_have_count(findings)
        page.select_option("#risk", "clean")
        expect(rows).to_have_count(total - findings)
    page.set_viewport_size({"width": 390, "height": 800})
    page.locator("[data-suite=sdks]").click()
    page.select_option("#group", "OpenAI Agents")
    page.fill("#query", "Lost reply")
    expect(rows).to_have_count(4)
    page.select_option("#risk", "risk")
    expect(rows).to_have_count(2)
    expect(page.locator("tbody")).to_contain_text("Missing receipt")
    page.locator("#reset").click()
    expect(rows).to_have_count(48)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def test_all_offline_months_match_live_service_and_replay(browser, page, tmp_path):
    """Exercise both transports. Recompute every history from its portable bytes."""
    from winnilab_worlds.experiment import settings

    page.goto(DEMO.as_uri())
    with serving() as url:
        live = browser.new_page()
        live.goto(url)
        for index, config in enumerate(settings()):
            def obtain(tab):
                return tab.evaluate("async c => JSON.stringify(await execute(c))", config)
            raw = obtain(page)
            assert obtain(live) == raw
            path = tmp_path / f"case-{index}.json"
            path.write_bytes(raw.encode())
            assert replay(path)["config"] == config
        live.close()
    assert len(list(tmp_path.glob("case-*.json"))) == 72
