"""Exercise the public PR queue lab, including an independently timed batch."""
import json
from urllib.parse import urljoin


def check_review(browser, root):
    page = browser.new_page(offline=root.startswith("file:"), reduced_motion="reduce")
    page.set_default_timeout(10000)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))

    def download():
        with page.expect_download() as event:
            page.click("#download")
        return json.loads(event.value.path().read_text())

    page.goto(urljoin(root, "index.html"))
    page.locator('a[href="pr-review.html"]').first.click()
    page.wait_for_load_state("load")
    page.get_by_role("heading", name="PR Review Lab", exact=True).wait_for()
    assert page.locator("#shop").evaluate("img => img.naturalWidth > 0")
    for step in range(5):
        for width in (320, 390, 820, 1360):
            page.set_viewport_size({"width": width, "height": 820})
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (step, width)
        if step < 4:
            page.click("#next")

    data = download()
    assert [data[r]["finish"] for r in ("baseline", "handoff", "routing", "trial")] == [357, 312, 355, 282]
    assert data["baseline"]["p90"] == 125 and data["trial"]["p90"] == 47
    assert data["trial"]["switches"] == 11
    for key in ("baseline", "handoff", "routing", "trial"):
        run = data[key]
        agents, reviewers = {}, {}
        for j in sorted(run["trace"], key=lambda j: j["assigned"]):
            assert agents.get(j["agent"], 0) <= j["assigned"]
            agents[j["agent"]] = j["ready"]
            assert j["ready"] == j["assigned"] + j["coding"] + j["prep"]
        for j in sorted(run["trace"], key=lambda j: j["start"]):
            assert reviewers.get(j["reviewer"], 0) <= j["start"]
            reviewers[j["reviewer"]] = j["done"]
            assert j["wait"] == j["start"] - j["ready"] >= 0
            assert j["done"] == j["start"] + j["review"] + j["context"] + j["switching"]
            assert j["review"] == data["jobs"][j["id"]-1]["review"]
    page.select_option("#inspect", "1")
    assert "PR #1 joins" in page.inner_text("#story")
    page.click("#next")
    page.fill("#reviewers", "1")
    page.select_option("#source", "custom")
    for bad in ("", "Area,0,1", "<img>,5,7", "A,1,1\n" * 101):
        page.fill("#rows", bad)
        assert page.is_disabled("#next")
    page.fill("#rows", "A,1,10\nB,2,10\nA,3,2")
    page.click("#next")
    page.fill("#context", "0")
    page.click("#next")
    page.check('[name="note"][value="short"]')
    assert page.input_value("#saved") == "0"
    page.check('[name="note"][value="none"]')
    page.click("#next")
    page.check('[name="policy"][value="short"]')
    page.click("#next")
    custom = download()
    assert custom["baseline"]["finish"] == 35
    assert custom["trial"]["finish"] == 29
    assert custom["trial"]["trace"][2]["start"] == 11
    assert "1 of 3 PRs waited longer" in page.inner_text("#comparison")
    page.click("#back")
    page.fill("#limit", "1")
    page.click("#next")
    assert download()["trial"]["finish"] == 35
    page.click("#restart")
    page.keyboard.press("Escape")
    assert page.is_visible("#download")
    page.click("#restart")
    page.click('#confirm button[value="yes"]')
    assert page.input_value("#source") == "example"
    assert page.input_value("#reviewers") == "2"
    assert not errors, errors
    page.close()
