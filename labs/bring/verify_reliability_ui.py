"""Inspect the published M21 comparisons and optionally exercise the offline Studio."""
import argparse
from copy import deepcopy
from hashlib import sha256
from itertools import product
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from winnilab import bundle
from bring.reliability import verify
from bring.studio import render


DEMO = Path(__file__).resolve().parents[2] / "docs/demos/m21.html"


def examples():
    raw = DEMO.read_text(encoding="utf-8").split('<script id="data" type="application/json">', 1)[1]
    data = json.loads(raw.split("</script>", 1)[0])
    grid = {}
    for pair in data:
        verify(pair)
        base = pair["baseline"]
        fault = (base["fault"] or {}).get("kind", "normal")
        key = base["agent"], fault, pair["after"]
        assert key not in grid, key
        grid[key] = pair
    agents = [f"agents11.{sdk}_app:run" for sdk in ("adk", "openai", "anthropic")]
    faults = ["normal", "before_commit", "lost_reply", "delayed_reply", "stale_read"]
    assert set(grid) == set(product(agents, faults, (1, 2)))
    assert grid[agents[0], "lost_reply", 2] == json.loads(DEMO.with_suffix(".json").read_bytes())
    return grid


def fits(page):
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), page.viewport_size
    assert page.locator("dialog[open]").evaluate_all("ds => ds.every(d => d.scrollWidth <= d.clientWidth)")


def exercise(page, pair):
    assert not page.is_visible("#comparison")
    assert page.is_disabled("#export")
    assert pair["baseline"]["agent"] in page.inner_text("#entry")

    def inspect(run):
        rows = page.locator("#timeline button")
        assert rows.count() == len(run["events"])
        i = next((i for i, event in enumerate(run["events"]) if event["kind"] == "fault"), 0)
        rows.nth(i).click()
        assert run["events"][i]["detail"] in page.inner_text("#inspector")
        ledger = page.inner_text("#ledger")
        for row in run["ledger"]:
            assert row["receipt"] in ledger
        assert ("R-2" in ledger) == (len(run["ledger"]) == 2)

    inspect(pair["baseline"])
    page.press("#fork", "Enter")
    assert page.is_visible("#comparison")
    inspect(pair["candidate"])
    rows = page.locator("#rows tr")
    for i, name in enumerate(["baseline", "candidate"]):
        assert pair[name]["verdict"] in rows.nth(i).inner_text().lower()
    page.click("#baseline")
    inspect(pair["baseline"])
    page.click("#candidate")
    fits(page)
    with page.expect_download() as export:
        page.click("#export")
    assert json.loads(export.value.path().read_bytes()) == pair
    assert "winnilab-reliability check" in page.inner_text("#guide")
    fits(page)
    page.keyboard.press("Escape")
    assert not page.is_visible("#guide")


def browser_check(grid):
    from playwright.sync_api import sync_playwright

    errors = []
    with sync_playwright() as pw, TemporaryDirectory() as tmp:
        browser = pw.chromium.launch(executable_path=os.getenv("WINNILAB_CHROMIUM"))
        page = browser.new_page(reduced_motion="reduce")
        page.context.set_offline(True)
        page.set_default_timeout(4500)
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.on("request", lambda request: errors.append(request.url)
                if request.url.startswith(("http:", "https:")) else None)
        page.goto(DEMO.as_uri())
        default = grid["agents11.adk_app:run", "lost_reply", 2]
        for width in (1360, 1024, 800, 390, 320):
            page.set_viewport_size({"width": width, "height": 880})
            page.reload()
            fits(page)
            page.click("#connect")
            assert "winnilab-reliability serve" in page.inner_text("#guide")
            fits(page)
            page.keyboard.press("Escape")
            exercise(page, default)
        page.set_viewport_size({"width": 1280, "height": 950})
        for (agent, fault, after), pair in grid.items():
            page.select_option("#agent", agent)
            page.select_option("#fault", fault)
            page.select_option("#checkpoint", str(after))
            exercise(page, pair)

        # An export from 'run --html' can contain a single user-defined agent.
        sample = deepcopy(default)
        for name in ("baseline", "candidate"):
            sample[name]["agent"] = "evening.classes:enroll"
        del sample["digest"]
        sample["digest"] = sha256(bundle.canonical(sample)).hexdigest()
        verify(sample)
        custom = Path(tmp) / "studio.html"
        custom.write_text(render([sample]), encoding="utf-8")
        page.goto(custom.as_uri())
        exercise(page, sample)
        browser.close()
    assert not errors, errors


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", action="store_true", help="Test interactions in Chromium")
    args = parser.parse_args()
    grid = examples()
    print(f"Verified {len(grid)} Studio comparisons and the default regression.")
    if args.browser:
        browser_check(grid)
        print("Verified offline timelines, ledgers, forks and exports across five widths.")
