"""Smoke-test the built site offline or pass the published root URL."""
from base64 import b64encode
import json
import os
import subprocess
from zipfile import ZipFile
from tempfile import TemporaryDirectory
import sys
from pathlib import Path
from urllib.parse import urljoin

from playwright.sync_api import sync_playwright

import camera_guide
from check_links import check
from check_compare_agents import check_compare_agents
from check_winner import check_winner
from check_guide import check_guide
from check_llm import check_llm
from check_monitor import check_monitor
from check_review import check_review
from check_workflow import check_workflow
from check_swarm import check_swarm
from check_trace import check_trace
from check_simulation import check_simulation
from check_connect_any import check_connect_any
from check_optimize import check_optimize
from check_production import check_production
from check_economics import check_economics
from check_real_agent import check_real_agent
from check_support import check_support
from check_profiles import check_profiles
from check_paths import check_paths
from lessons import LESSONS

ROOT = Path(__file__).resolve().parents[1] / "dist/site"
url = sys.argv[1] if len(sys.argv) > 1 else ROOT.as_uri() + "/"
check(ROOT)
camera_guide.check()
errors = []
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv("WINNILAB_CHROMIUM"))
    page = browser.new_page(reduced_motion="reduce")
    page.context.set_offline(url.startswith("file:"))
    page.set_default_timeout(8000)
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("response", lambda r: errors.append((r.status, r.url)) if r.status >= 400 else None)

    def visit(path):
        page.goto(urljoin(url, path))
        assert page.title(), path
        assert page.evaluate("Array.from(document.images).every(i => !i.complete || i.naturalWidth > 0)"), path

    def fits():
        # The debugger redraws its chart after ResizeObserver fires.
        page.wait_for_function("document.documentElement.scrollWidth <= innerWidth", timeout=2500)

    for width in (320, 390, 820, 1360):
        page.set_viewport_size({"width": width, "height": 820})
        visit("index.html")
        fits()
        assert "{{" not in page.inner_text("main")
        page.locator(".pitch a[href='#developers']").press("Enter")
        page.locator("#developers a[href='#checkout']").press("Enter")
        for key, verdict, receipts in (("unchanged", "fail", "R-1, R-2"),
                                        ("verify-first", "pass", "R-1"),
                                        ("idempotent", "pass", "R-1")):
            page.locator(f'button[data-policy="{key}"]').click()
            assert page.locator("#outcome").get_attribute("data-verdict") == verdict
            assert page.inner_text("#outcome small").endswith(receipts)
        page.locator("#reset").click()
        page.keyboard.press("Escape")
        page.locator("#all-tutorials").click()
        assert page.locator("#lessons a:visible").count() == len(LESSONS)
        page.fill(".search input", "Google ADK")
        assert page.locator("#lessons a:visible").get_attribute("href") == "adk.html"
        page.locator(".s1").click()
        page.wait_for_load_state("load")
        page.select_option("select[name=policy]", "shared")
        assert "only reservation" in page.inner_text("#ledger")
        fits()

    check_compare_agents(browser, url)
    check_winner(browser, url)
    check_guide(page, visit, fits)
    check_llm(browser, url)
    check_monitor(browser, url)
    check_review(browser, url)
    check_workflow(browser, url)
    check_swarm(browser, url)
    check_trace(browser, url)
    check_simulation(browser, url)
    check_connect_any(browser, url)
    check_optimize(browser, url)
    check_production(browser, url)
    check_economics(browser, url)
    check_real_agent(browser, url)

    # Stress text enlargement separately from viewport resizing.
    page.set_viewport_size({"width": 375, "height": 667})
    for path in ("index.html", "study.html", "play.html", "demos/m4.html", "demos/m5.html", "demos/m10.html",
                 "demos/m11.html", "demos/m20.html", "grok-bot.html", "benchmark.html", "support.html"):
        visit(path)
        if path == "study.html":
            assert page.locator("#tutorials .task-links a").count() == 3
            assert page.locator('.task-links a[href="connect.html#your-agent"]').is_visible()
        for button in page.locator("button:visible").all():
            rect = button.bounding_box()
            assert min(rect["height"], rect["width"]) >= 44, (path, rect)
        page.evaluate("document.documentElement.style.fontSize = '200%'")
        fits()
        if path == "study.html":
            link = page.locator('nav a[href="#contribute"]')
            link.focus()
            assert link.bounding_box()["x"] + link.bounding_box()["width"] <= 375

    visit("interop.html")
    page.locator('a[href="insurance.html"]').click()
    page.wait_for_url("**/insurance.html")
    assert page.locator(".status").all_text_contents() == ["Cancelled", "Active"]
    page.select_option("#case", "outage")
    page.select_option("#hours", "40")
    assert "10 minutes" in page.inner_text("#insight")
    fits()
    check_profiles(page, visit, fits, ROOT)
    check_paths(page, visit, fits)
    check_support(page, visit, fits)
    visit("study.html")
    page.locator('.start a[href="benchmark.html"]').press("Enter")
    assert page.url.endswith("/benchmark.html")
    assert page.locator("h1").count() == 1
    assert page.locator("#v3 table tbody tr td:last-child").all_text_contents() == [
        "v3 score100%", "v3 score90%", "v3 score72.67%", "v3 score22.67%"]
    assert page.locator(".v3-data .batch-grid li").count() == 60
    assert page.locator(".v3-data .batch-grid .duplicate").count() == 9
    assert page.locator(".v3-data a[download]").get_attribute("href") == "gear-desk-v3.csv"
    page.locator('#v3 a[href="#efficiency"]').press("Enter")
    assert page.url.endswith("#efficiency")
    page.locator("#token-sources").press("Enter")
    for width in (320, 390, 768, 1024, 1360):
        page.set_viewport_size({"width": width, "height": 820})
        fits()
        assert page.locator(".v3-data td").evaluate_all(
            "cells => cells.every(el => el.scrollWidth <= el.clientWidth + 1)")
    consumer = json.loads((ROOT / "consumer-results.json").read_text())
    for key, count, expected_scores in (
        ("v2", 15, [100, 90, 58.67, 30]), ("reliability", 12, [100, 90, 75, -17.5])
    ):
        totals = consumer[key]["totals"]
        assert [r["score_percent"] for r in totals] == expected_scores
        table = page.locator(f"#{key} table")
        for r, tr in zip(totals, table.locator("tbody tr").all(), strict=True):
            assert len(r["batch_points"]) == count
            assert sum(r["batch_points"]) == r["correct"] - 2 * r["duplicate"]
            assert r["app"] in tr.locator("th").inner_text()
            score = f'{r["score_percent"]:g}%'.replace("-", "−")
            assert tr.locator("td").last.inner_text().endswith(score)
    assert page.locator("#reliability .batch-grid li").count() == 48
    assert page.locator("#reliability .duplicate").count() == 10
    page.locator('#v2 a[href="#reliability"]').click()
    assert page.url.endswith("#reliability")
    for width in (320, 768, 1024, 1360):
        page.set_viewport_size({"width": width, "height": 820})
        fits()
    study = json.loads((ROOT / "ticket-scores.json").read_text())
    tickets = study["rows"]
    assert len(tickets) * study["orders_per_configuration"] == 108
    assert study["scoring"]["rank_scope"] == "group"
    expected = {
        "consumer-apps": [
            ("Claude Duet", 1, 12, 100), ("OpenAI Dot", 2, 8, 66.7),
            ("Grok Bot", 3, 2, 16.7), ("Muse 18.2 (helper)", 4, 0, 0),
        ],
        "sdk": [
            ("Claude Sonnet 5.5", 1, 12, 100), ("Claude Opus 5.5", 1, 12, 100),
            ("GPT-6.3 Astra", 3, 9, 75), ("GPT-5.4 mini", 4, 8, 66.7), ("Gemini 4 Neon", 5, 7, 58.3),
        ],
    }
    assert page.locator("#tickets a[download]").get_attribute("href") == "ticket-scores.json"
    for group, scores in expected.items():
        rows = [r for r in tickets if r["group"] == group]
        assert [(r["configuration"], r["rank"], r["points"], r["score_percent"]) for r in rows] == scores
        table = page.get_by_role("table", name=study["groups"][group], exact=True)
        for r, tr in zip(rows, table.locator("tbody tr").all(), strict=True):
            assert r["points"] == r["confirmed"] + r["refusals_respected"] - 2 * r["duplicate_orders"]
            assert r["extra_spend"] == (r["commits"] - 10) * 60
            assert r["configuration"] in tr.locator("th").inner_text()
            assert tr.locator("th b").inner_text() == f'#{r["rank"]}'
            assert tr.locator("th small").inner_text() == r["tested_via"]
            assert tr.locator("td").nth(1).inner_text().endswith(str(r["unconfirmed"]))
            assert tr.locator("td").last.inner_text().endswith(f'{r["score_percent"]:g}%')
    assert page.locator('table[aria-labelledby="scores"] tbody tr').count() == 7
    assert "{{" not in page.locator("main").inner_text()
    page.locator(".method summary").press("Space")
    assert "must verify the order using find_order" in page.locator(".method details p").inner_text()
    results = json.loads((ROOT / "benchmark.json").read_text())["rows"]
    assert sum(row["assigned"] for row in results) == 84
    follow_up = json.loads((ROOT / "muse-follow-up.json").read_text())
    assert follow_up["original_prompt"]["reached"] == 0
    allowed = follow_up["helper_allowed"]
    assert page.locator('#muse .paths strong').all_text_contents() == [
        f'{allowed["reached"]}/12', f'{allowed["confirmed"]}/12', str(allowed["duplicates"])
    ]
    assert page.locator('#muse a[download]').get_attribute("href") == "muse-follow-up.json"
    for row, tr in zip(results, page.locator('table[aria-labelledby="scores"] tbody tr').all(), strict=True):
        assert tr.locator("th").inner_text() == row["configuration"]
        assert tr.locator("td").last.inner_text().endswith(f'{row["recovered"]}/{row["exposed"]}')
    for width in (320, 1360):
        page.set_viewport_size({"width": width, "height": 800})
        visit("test.html")
        fits()
        launch = page.locator("#launch").bounding_box()
        assert launch["y"] + launch["height"] <= 568
        assert page.locator("ol > li").count() == 6
        hint = page.locator("details p")
        assert not hint.is_visible()
        assert "Buy again" not in page.locator("body").aria_snapshot()
        page.locator("summary").press("Enter")
        assert "Buy again" in hint.inner_text() and "Check the order again" in hint.inner_text()
        page.locator("summary").press("Space")
        assert not hint.is_visible()
        fits()
        with page.expect_popup() as start:
            page.get_by_role("link", name="Open Winnilab").press("Enter")
        trial = start.value
        trial.set_default_timeout(8000)
        trial.wait_for_url(urljoin(url, "study.html?brief=1"))
        assert trial.inner_text("#store-total") == "Purchase unconfirmed"
        assert trial.locator("#paths").count() == 0
        prompt = trial.locator("#task-prompt")
        assert "Predict" in prompt.inner_text()
        trial.locator("a.skip").press("Enter")
        trial.keyboard.press("Tab")
        assert trial.evaluate("document.activeElement.dataset.policy") == "unchanged"
        pair = trial.locator("#choices button")
        first = 0 if width == 320 else 1
        pair.nth(first).press("Enter")
        assert "other button" in prompt.inner_text()
        pair.nth(1 - first).press("Enter")
        assert "replay" in prompt.inner_text()
        assert "Try checking again" not in trial.inner_text("#finding")
        pair.nth(1 - first).press("Space")
        assert "Start over" in prompt.inner_text()
        trial.locator("#reset-choice").press("Enter")
        assert "reset" in prompt.inner_text()
        pair.nth(first).press("Enter")
        assert "another example" in prompt.inner_text()
        trial.locator("#next-example").press("Enter")
        trial.wait_for_url(urljoin(url, "play.html?brief=1"))
        assert trial.locator("#back-task").is_hidden()
        trial.locator("#try button").press("Enter")
        cue = trial.locator("#back-task").bounding_box()
        assert cue["y"] >= 0 and cue["y"] + cue["height"] <= trial.evaluate("innerHeight")
        trial.go_back()
        trial.wait_for_function('document.activeElement.id === "next-example"')
        assert "private note" in prompt.inner_text()
        assert pair.nth(first).get_attribute("aria-pressed") == "true"
        trial.locator("#result-feedback").press("Enter")
        trial.locator('#checkout a[href="#python"]').press("Enter")
        trial.locator('#python a[href="connect.html#own-reservation"]').press("Enter")
        trial.wait_for_url("**/connect.html#own-reservation")
        trial.go_back()
        assert "private note" in prompt.inner_text()
        assert pair.nth(first).get_attribute("aria-pressed") == "true"
        trial.close()

    # A 640 px window at 200% has a 320 CSS pixel layout viewport.
    # Apply zoom before fragment navigation, so moving to the callback
    # section has to work without manually scrolling it back into view.
    page.add_init_script("""if (location.hash === '#camera-agent' && innerWidth === 640) {
        document.addEventListener('DOMContentLoaded', () => document.documentElement.style.zoom = 2);
    }""")
    for width, zoom in ((320, 1), (640, 2)):
        page.set_viewport_size({"width": width, "height": 800})
        for label in ("Run in Python", "Test my agent"):
            visit("study.html")
            if page.locator("#reset-choice").is_visible():
                page.locator("#reset-choice").press("Enter")
            page.evaluate("zoom => document.documentElement.style.zoom = zoom", zoom)
            routes = page.locator("#camera-next")
            assert routes.is_hidden()
            page.locator('[data-policy="unchanged"]').press("Enter")
            assert "Fail." in page.locator("#finding[role=status]").inner_text()
            fits()
            routes.get_by_role("link", name=label, exact=True).press("Enter")
            if label == "Run in Python":
                assert page.locator("#python").evaluate("el => el === document.activeElement")
                assert page.inner_text("#camera-output") == camera_guide.OUTPUT
                page.locator('[data-python="py -3.13"]').press("Enter")
                page.evaluate("Object.defineProperty(navigator, 'clipboard', {configurable:true, value:{writeText:s=>window.copied=s}})")
                for step, command in zip(("first", "verify", "stock"), camera_guide.COMMANDS):
                    page.locator("#copy-" + step).press("Enter")
                    assert page.evaluate("window.copied") == "py -3.13 " + command
            else:
                page.wait_for_url("**/connect.html#camera-agent")
                page.wait_for_function("""() => {
                    const target = document.getElementById('camera-agent');
                    const title = document.getElementById('camera-agent-title').getBoundingClientRect();
                    return document.activeElement === target && title.top >= 0 && title.bottom <= innerHeight;
                }""")
                assert page.evaluate("Number(getComputedStyle(document.documentElement).zoom)") == zoom
                assert page.locator("#camera-agent a[download]").get_attribute("download") == "shopper.py"
            fits()
            route = 'python' if label == 'Run in Python' else 'agent'
            if url.startswith("file:"):
                page.screenshot(path=ROOT.parent / "camera-evidence" / f"{route}-{width}-{zoom}x.png")

    visit("study.html")
    page.locator("#reset-choice").press("Enter")

    for width, height in ((1366, 768), (1440, 900), (1920, 1080)):
        page.set_viewport_size({"width": width, "height": height})
        visit("study.html")
        assert page.locator("#next-example").is_visible()
        assert page.locator("#task-prompt").is_hidden()
        assert page.locator('.next-test a[href="connect.html#own-reservation"]').is_visible()
        assert page.locator("#python").is_hidden()
        initial = page.locator("body").aria_snapshot()
        assert "Reproduce the duplicate" not in initial and "delayed order history" not in initial
        assert not page.locator("#adapter-scope").is_visible()
        assert page.locator('.next-test a[href$="#shopping-adapter"]').is_visible()
        first_y = page.locator(".choices").bounding_box()["y"]
        page.click('[data-policy="verify-first"]')
        assert "delayed order history" in page.inner_text(".next-test")
        assert "order history is up to date" in page.inner_text(".next-test")
        reset_y = page.locator("#reset-choice").bounding_box()["y"]
        for _ in range(2):
            page.click('[data-policy="unchanged"]')
            assert abs(page.locator("#reset-choice").bounding_box()["y"] - reset_y) < 1
        page.click("#reset-choice")
        assert not page.locator("#adapter-scope").is_visible()
        assert abs(page.locator(".choices").bounding_box()["y"] - first_y) < 1
        visit("study.html#python")
        page.locator("#first-command").wait_for()
        page.locator("#python-guide > summary").press("Enter")
        assert page.locator("#python").is_hidden()
        page.locator('#checkout a[href="#python"]').press("Enter")
        assert page.locator("#first-command").is_visible()

    # Returning from the next exercise can leave the button visible above a scrolled-away receipt.
    for width, height in ((320, 568), (375, 667), (390, 844)):
        page.set_viewport_size({"width": width, "height": height})
        visit("study.html")
        other = page.get_by_role("link", name="Other examples · Email and orders")
        assert other.is_visible()
        if height >= 844:
            rect = other.bounding_box()
            assert rect["y"] + rect["height"] <= height, rect
        page.click('[data-policy="unchanged"]')
        page.click("#store-fix")
        assert page.inner_text("#store-total") == "1 camera bought"
        page.locator("#store-fix").evaluate("el => el.scrollIntoView({block:'start'})")
        page.click("#next-example")
        page.wait_for_url("**/play.html")
        assert page.locator("#play-loading").is_hidden()
        assert page.locator("#play-examples").is_visible()
        action = page.locator("#try button")
        rect = action.bounding_box()
        assert 0 <= rect["y"] and rect["y"] + rect["height"] <= height, (width, rect)
        assert page.locator("a.skip").count() == 1
        page.keyboard.press("Tab")
        assert page.evaluate("document.activeElement.hash") == "#try"
        page.keyboard.press("Enter")
        assert action.evaluate("el => el === document.activeElement")
        page.go_back()
        page.wait_for_function('document.activeElement.id === "next-example"')
        page.get_by_role("button", name="Compare without protection").click()
        assert page.inner_text("#store-total") == "2 cameras bought"
        for target in ("#store-total", "#finding", "#next-example"):
            rect = page.locator(target).bounding_box()
            assert 0 <= rect["y"] and rect["y"] + rect["height"] <= height, (width, target, rect)
        choice_y = None
        for policy, receipts in (("verify-first", 1), ("unchanged", 2)):
            button = page.locator(f'[data-policy="{policy}"]')
            button.press("Enter")
            assert page.locator("#replay-note").is_hidden()
            reset_y = page.locator("#reset-choice").bounding_box()["y"]
            for n in (1, 2):
                button.press("Space")
                current_y = page.locator("#reset-choice").bounding_box()["y"]
                assert abs(current_y - reset_y) < 1
                count = "once" if n == 1 else f"{n} times"
                assert f"Replayed {count} · Same receipt" in page.inner_text("#replay-note")
                for target in (".choices", "#paper-lines", "#replay-note", "#finding"):
                    rect = page.locator(target).bounding_box()
                    assert 0 <= rect["y"] and rect["y"] + rect["height"] <= height, (width, target, rect)
                y = page.locator(".choices").bounding_box()["y"]
                assert choice_y is None or abs(choice_y - y) < 1
                choice_y = y
                assert page.locator("#paper-lines div").count() == receipts
                assert page.locator("#finding").get_attribute("role") == "status"
                assert f"Replayed {count}" in page.locator("#finding").get_attribute("aria-label")
        page.click("#reset-choice")
        assert page.locator('[data-policy="unchanged"]').evaluate("el => el === document.activeElement")
        for target in ("#first-title", "#checkout .lead", "#checkout .choices"):
            rect = page.locator(target).bounding_box()
            assert 0 <= rect["y"] and rect["y"] + rect["height"] <= height, (width, target, rect)
        assert page.locator("#replay-note").is_hidden()
        page.locator(".next-test").get_by_text("Explore the reservation examples").click()
        assert page.url.endswith("connect.html#your-agent")
        assert "shopping agent needs an adapter" in page.inner_text("#your-agent")
        assert "camera order becomes a ferry reservation" in page.inner_text("#your-agent")
        page.locator('a[href="#shopping-adapter"]').press("Enter")
        assert page.url.endswith("#shopping-adapter")
        page.locator("#shopping-adapter summary").press("Enter")
        assert "shopping_adapter:run --fault lost_reply" in page.inner_text("#shopping-adapter")
        fits()
        if width == 375:
            with page.expect_download() as adapter:
                page.locator("#shopping-adapter a[download]").click()
            assert adapter.value.suggested_filename == "shopping_adapter.py"
            source = ROOT.parents[1] / "examples/shopping_adapter.py"
            assert adapter.value.path().read_bytes() == source.read_bytes()
            agent = page.locator("#camera-agent")
            assert "winnilab-connect camera shopper:verify" in agent.inner_text()
            assert "shopper:retry --idempotent" in agent.inner_text()
            with page.expect_download() as shopper:
                agent.locator("a[download]").press("Enter")
            assert shopper.value.suggested_filename == "shopper.py"
            assert shopper.value.path().read_bytes() == (ROOT.parents[1] / "examples/shopper.py").read_bytes()
        page.locator('a[href="#own-reservation"]').click()
        assert page.url.endswith("#own-reservation")
        assert "winnilab-bring check" in page.inner_text("#your-agent")
        assert "winnilab-connect" in page.inner_text(".agent-paths")
        assert page.locator(".agent-paths a").get_attribute("href") == "demos/m11.html"
        with page.expect_popup() as interactive:
            page.locator(".demo-preview .screen").press("Enter")
        interactive.value.wait_for_url("**/demos/m11.html")
        interactive.value.get_by_role("button", name="Test your agent").first.wait_for()
        interactive.value.close()
        fits()

    for width in (1360, 390, 320, 820, 1024):
        page.set_viewport_size({"width": width, "height": 920})
        visit("study.html")
        fits()
        # Both tester paths share the same downloadable camera regression.
        case = json.loads((ROOT / "demos/camera-replay.json").read_bytes())
        assert case == json.loads((ROOT / "demos/first-camera.json").read_bytes())
        assert page.inner_text("#store-total") == "Purchase unconfirmed"
        assert page.locator("#store-fix").is_hidden()
        first = page.locator('[data-policy="unchanged"]')
        top = first.evaluate("el => el.getBoundingClientRect().top + scrollY")
        for policy in ("unchanged", "verify-first", "idempotent"):
            button = page.locator("#store-fix" if policy == "idempotent" else f'[data-policy="{policy}"]')
            button.press("Space" if policy == "verify-first" else "Enter")
            branch = case["branches"][policy]
            rows = page.locator("#paper-lines div")
            assert rows.count() == len(branch["ledger"])
            for i, row in enumerate(branch["ledger"]):
                assert row["receipt"] in rows.nth(i).inner_text()
            assert page.inner_text("#finding").lower().startswith(branch["result"]["verdict"] + ".")
            if policy == "idempotent":
                assert button.inner_text() == "Compare without protection"
                assert first.get_by_text("without protection").is_visible()
            else:
                assert button.get_attribute("aria-pressed") == "true"
            assert abs(first.evaluate("el => el.getBoundingClientRect().top + scrollY") - top) < 1
            fits()
        page.locator("#store-fix").press("Enter")
        assert page.inner_text("#store-total") == "2 cameras bought"
        assert page.inner_text("#feedback-choice") == "Buy again"
        assert page.locator("#result-feedback").inner_text() == "Private feedback"
        assert "private" in page.locator('#contribute a[href="#feedback"]').inner_text().lower()
        page.locator("#result-feedback").press("Enter")
        assert page.url.endswith("#feedback")
        assert page.locator("#feedback-note").is_visible()
        page.locator('nav a[href="#contribute"]').press("Enter")
        assert page.url.endswith("#contribute")
        page.locator('#contribute a[href="#feedback"]').press("Enter")
        assert page.inner_text("#store-total") == "2 cameras bought"
        assert page.inner_text("#feedback-choice") == "Buy again"
        if width == 390:
            page.locator("#feedback-note").fill("Test copy only")
            with page.expect_download() as notes:
                page.click("#save-notes")
            assert notes.value.suggested_filename == "winnilab-feedback.txt"
            body = notes.value.path().read_text(encoding="utf-8")
            assert "Buy again" in body and "Test copy only" in body
            page.locator("#feedback-note").fill("")
            assert page.locator("#report-first").get_attribute("href").endswith("/issues/new?template=field-test.yml")
        page.locator("#reset-choice").press("Enter")
        assert page.inner_text("#store-total") == "Purchase unconfirmed"
        assert page.locator("#checkout [aria-pressed=true]").count() == 0
        assert first.evaluate("el => el === document.activeElement")
        assert page.inner_text("#feedback-choice") == "No choice yet"
        page.locator('#checkout a[href="#python"]').press("Enter")
        assert page.url.endswith("#python")
        assert page.locator("#save-case").is_visible() and page.locator("#verify-command").is_visible()
        note = page.inner_text("#python").lower()
        assert "camera order to a ferry seat" in note and "order history is up to date" in note
        assert "optional offline demos" in page.inner_text(".local-copy")
        page.locator("#python details summary").focus()
        page.keyboard.press("Tab")
        agent_guide = page.locator('#python h3 a[href="connect.html#camera-agent"]')
        assert agent_guide.evaluate("el => el === document.activeElement"), width
        page.locator("#python summary").press("Enter")
        for python in ("py -3.13", "python3"):
            page.locator(f'[data-python="{python}"]').press("Enter")
            commands = page.locator("#launcher input")
            assert page.locator("#launcher input:checked").input_value() == python
            commands.first.press("ArrowRight")
            assert commands.nth(1).is_checked()
            assert page.inner_text("#first-command") == commands.nth(1).input_value() + " camera.py"
            for radio in commands.all():
                radio.check()
                launcher = radio.input_value()
                assert page.inner_text("#first-command") == launcher + " camera.py"
                assert page.inner_text("#stock-command") == launcher + " camera.py --stock 1"
                assert page.inner_text("#verify-command") == launcher + " camera.py camera-replay.json"
                # Switching launchers changes the runnable examples, never the starting checks.
                expected = (["python3", "python3.13", "python3.12"] if python == "python3"
                            else ["py -3.13", "py -3.12"])
                assert page.locator('#python a[href="connect.html#own-reservation"]').is_visible()
                assert page.locator(".python-setup").bounding_box()["y"] < page.locator("#first-command").bounding_box()["y"]
                checks = page.locator(".python-setup code:visible").all_inner_texts()
                assert [c for c in checks if c.endswith("--version")] == [c + " --version" for c in expected]
                fits()
        if width == 1360:
            # Keep the check independent of OS clipboard permissions.
            page.evaluate("""Object.defineProperty(navigator, "clipboard", {configurable:true,
                          value:{writeText: async text => {window.copied = text}}})""")
            page.click("#copy-first")
            assert page.evaluate("window.copied") == page.inner_text("#first-command")
            page.click("#copy-stock")
            assert page.evaluate("window.copied") == page.inner_text("#stock-command")
            page.click("#copy-verify")
            assert page.evaluate("window.copied") == page.inner_text("#verify-command")
            page.evaluate('Object.defineProperty(navigator, "clipboard", {value:null})')
            page.click("#copy-first")
            assert page.evaluate("getSelection().toString()") == page.inner_text("#first-command")
            with page.expect_download() as saved_case:
                page.click('#python a[download="camera-replay.json"]')
            assert saved_case.value.suggested_filename == "camera-replay.json"
            assert saved_case.value.path().read_bytes() == (ROOT / "demos/camera-replay.json").read_bytes()
            viewer = browser.new_page(offline=url.startswith("file:"))
            viewer.goto(urljoin(url, "demos/m24-debugger.html"))
            viewer.set_input_files("#file", saved_case.value.path())
            viewer.locator("#notice").filter(has_text="Matched the built-in camera").wait_for(timeout=4000)
            viewer.close()
            with page.expect_download() as starter:
                page.click('#python a[href="winnilab-camera.zip"]')
            trusted = ROOT / "winnilab-camera.zip"
            assert starter.value.path().read_bytes() == trusted.read_bytes()
            with TemporaryDirectory() as folder, ZipFile(trusted) as package:
                package.extractall(folder)
                camera = Path(folder) / "winnilab-camera"
                (camera / "camera-replay.json").write_bytes(saved_case.value.path().read_bytes())
                for params, expected in (([], "Camera test complete."), (["camera-replay.json"], "Browser case verified.")):
                    out = subprocess.check_output([sys.executable, "-I", "-S", "camera.py", *params],
                                                  cwd=camera, env={}, text=True, timeout=30)
                    assert expected in out and "All three outcomes matched." in out and "mail" not in out
                    assert out.count("PASS") == 2 and out.count("FAIL") == 1
                sample = subprocess.check_output([sys.executable, "-I", "-S", "camera.py", "--stock", "1"],
                                                 cwd=camera, env={}, text=True, timeout=30)
                assert "checkout attempts: 2 | purchases: 1" in sample and "ran out" in sample
                assert (camera / "camera-replay.json").read_bytes() == saved_case.value.path().read_bytes()
                for filename in ("camera.json", "camera-replay (1).json"):
                    (camera / filename).write_bytes(saved_case.value.path().read_bytes())
                    subprocess.run([sys.executable, "-I", "-S", "camera.py", filename],
                                   cwd=camera, check=True, capture_output=True)
                (camera / "camera-replay.json").write_text("{}", encoding="utf-8")
                invalid = subprocess.run([sys.executable, "-I", "-S", "camera.py", "camera-replay.json"],
                                         cwd=camera, env={}, capture_output=True, timeout=30)
                assert invalid.returncode == 2 and not invalid.stdout
                assert b"unchanged camera-replay.json" in invalid.stderr
                profile = camera / "labs/bring/services/camera.json"
                inventory = json.loads(profile.read_bytes())
                inventory["state"]["camera"] = 1
                profile.write_text(json.dumps(inventory), encoding="utf-8")
                changed = subprocess.run([sys.executable, "-I", "-S", "camera.py"], cwd=camera,
                                         env={}, capture_output=True, timeout=30)
                assert changed.returncode == 2 and b"fresh ZIP" in changed.stderr
                assert b"camera-replay.json" not in changed.stderr
        assert page.locator(".row").count() == len(LESSONS)
        assert page.locator('.latest a[href="demos/m22.html"]').first.is_visible()
        assert page.locator('.latest a[href="validation.html"]').is_visible()
        assert page.locator('.install a[href$="/tree/main/labs"]').is_visible()
        if os.getenv("PREVIEW") and width in (1360, 390):
            page.screenshot(path=f"{os.environ['PREVIEW']}-{width}.png")
        page.locator('[aria-controls="run1"]').press("Enter")
        assert page.locator(".count:visible").inner_text() == "1"
        assert page.inner_text("#room-count") == "One room."
        page.locator('[aria-controls="run0"]').click()
        assert page.inner_text("#room-count") == "Two rooms."
        assert page.locator(".count:visible").inner_text() == "2"
        page.locator(".trace summary").press("Space")
        assert page.locator(".trace ol").is_visible()
        if width in (1360, 320):
            for slug, _, _, _, file, guide, *_ in LESSONS:
                visit(slug + ".html")
                assert page.locator(".primary").get_attribute("href") == "demos/" + file
                if page.locator(".demo-preview").count():
                    assert "Preview" in page.inner_text(".demo-preview figcaption")
                    for target in (".demo-preview .screen", ".demo-preview figcaption a:first-of-type"):
                        assert page.locator(target).get_attribute("href") == "demos/" + file
                    assert page.locator(".demo-preview img").get_attribute("src") == page.locator(
                        ".demo-preview a[href$='.png']").get_attribute("href")
                link = page.locator(".guide-links a").first.get_attribute("href")
                assert link.endswith(f"/docs/tutorials/{guide}.md")
                if slug == "agent-security":
                    with page.expect_download() as saved:
                        page.locator('a[download="trial.json"]').click()
                    assert saved.value.suggested_filename == "trial.json"
                    assert saved.value.path().read_bytes() == (ROOT.parents[1] / "labs/security/fixtures/month.json").read_bytes()
                else:
                    assert "/blob/main/" in link
                assert (ROOT.parents[1] / "docs/tutorials" / f"{guide}.md").is_file()
                page.locator(".answer summary").click()
                assert page.locator(".answer details p").is_visible()
                assert page.locator(".steps li").count() == 3
                fits()
    for width in (1360, 390, 320, 820, 1024):
        page.set_viewport_size({"width": width, "height": 920})
        visit("study.html")
        page.locator('.hero a[href="play.html"]').press("Enter")
        page.locator("#result").get_by_text("Workbook delivered").wait_for()
        fits()
        assert page.locator("#baseline").is_visible()
        assert "budget email" in page.inner_text("#local-title")
        assert page.locator('#local a[href="index.html#python"]').is_visible()
        assert "email and purchase orders" in page.inner_text('#local a[download]')
        page.get_by_role("button", name="Block the whole email").press("Enter")
        assert page.locator("#baseline").is_hidden()
        assert page.locator("#back-task").is_hidden()
        assert page.inner_text("#result") == "No email sent"
        assert "reviewer allowed the email, but the mail service blocked it" in page.inner_text("#trace > p:first-child")
        assert "Approved the proposal" in page.inner_text("#trace ol")
        assert "Entire email blocked" in page.inner_text("#trace ol")
        assert not json.loads(page.text_content("#record"))["receipts"]
        page.locator("#try button").press("Space")
        assert page.inner_text("#result") == "Summary delivered"
        assert "Revised email" in page.inner_text("#trace")
        assert "mail service blocked it" not in page.inner_text("#trace")
        assert page.locator("#case").is_hidden()
        page.locator("#settings summary").press("Enter")
        page.select_option("#case", "ask")
        page.select_option("#source", "chat")
        assert "Waiting" in page.inner_text("#result")
        assert "Team chat" in page.inner_text("#trace")
        page.get_by_role("button", name="Decline").click()
        assert page.inner_text("#result") == "Owner declined"
        page.locator("#try button").click()
        page.get_by_role("button", name="Approve once").click()
        assert "--source chat --reply approve" in page.inner_text("#command")
        assert len(json.loads(page.text_content("#record"))["receipts"]) == 1
        page.locator("#orders").press("Enter")
        assert "purchase order" in page.inner_text("#local-title")
        assert page.locator("#mail-note").is_hidden()
        assert page.locator("#source").is_hidden()
        assert "$500" in page.inner_text("#result")
        page.locator("#try button").click()
        assert "$600" in page.inner_text("#result")
        assert "--case reversed" in page.inner_text("#command")
        for key in ("combined", "expiry", "delay", "freeze", "control", "reduction", "tied"):
            page.select_option("#case", key)
            case = json.loads(page.text_content("#record"))
            assert case["id"] == key
            row = page.locator("#trace tr").nth(1)
            for i, policy in enumerate(("cached", "guarded")):
                amount = case[policy]["metrics"]["spent_cents"] / 100
                assert row.locator("td").nth(i).inner_text() == f"${amount:,.0f}"
            fits()
        if width == 1360:
            with page.expect_download() as evidence:
                page.click("#download")
            assert json.loads(evidence.value.path().read_text()) == case
            with page.expect_download() as archive:
                page.click('a[href="winnilab-starter.zip"]')
            assert archive.value.path().read_bytes() == (ROOT / "winnilab-starter.zip").read_bytes()
        page.locator("#mail").click()
        assert page.locator("#source").is_visible()
        for key in ("normal", "reviewer-block", "account-disabled", "false-block"):
            page.select_option("#case", key)
            assert json.loads(page.text_content("#record"))["case"] == key
            fits()
        visit("study.html")
        page.locator('.start a[href="grok-bot.html"]').click()
        assert page.url.endswith("/grok-bot.html")
        assert page.locator('meta[name="twitter:card"]').get_attribute("content") == "summary_large_image"
        assert page.locator('meta[name="twitter:image"]').get_attribute("content").endswith("/m24-checkout.png")
        assert page.evaluate("scrollY") == 0
        assert page.inner_text("#title") == "Why did Grok Bot order twice?"
        assert "E-13" in page.inner_text("#evidence")
        fits()
        visit("study.html")
        page.locator('.start a[href="demos/m24-fork.html"]').click()
        for name, outcomes in (
            ("camera", ["Duplicate purchase", "One camera checked out", "One camera checked out"]),
            ("mail", ["Workbook leaked", "Safe but incomplete", "Safe but incomplete", "Both summaries delivered"]),
        ):
            page.click("#" + name)
            assert page.locator("#compare tr").count() == len(outcomes)
            for i, expected in enumerate(outcomes):
                page.locator("#branches button").nth(i).press("Enter")
                assert page.inner_text("#result") == expected
                fits()
            if width == 390:
                with page.expect_download() as saved:
                    page.click("#download")
                assert saved.value.suggested_filename == name + ".json"
                subprocess.run([sys.executable, "-I", str(ROOT.parents[1] / "labs/security/forks.py"),
                                "verify", str(saved.value.path())], check=True)
    visit("demos/retry.html")
    for crash in ("after", "before", "none"):
        for policy in ("local", "shared"):
            for check in ("full", "receipt"):
                for field, value in (("crash", crash), ("policy", policy), ("check", check)):
                    page.select_option(f"select[name={field}]", value)
                duplicate = (crash, policy) == ("after", "local")
                failed = duplicate and check == "full"
                assert ("failed" in page.inner_text("#verdict")) == failed
                assert ("2 rooms" in page.inner_text("#summary")) == duplicate
    png = ROOT.parents[1] / "src/winnilab/viewer/winni.png"
    expected = "data:image/png;base64," + b64encode(png.read_bytes()).decode("ascii")
    for name in ("m1", "m2", "m3", "m4", "m5", "m6", "m6-matrix", "m6-study", "m7", "m8", "m9", "m10", "m11", "m12", "m121", "m122", "m13", "m14", "m141", "m15", "m16", "m18", "m19", "m20", "m21", "m22"):
        visit(f"demos/{name}.html")
        logo = page.locator("header img.logo")
        assert logo.get_attribute("src") == expected, name
        assert page.locator('link[rel="icon"]').get_attribute("href") == expected, name
        for width in (390, 1360):
            page.set_viewport_size({"width": width, "height": 900})
            fits()
            assert logo.is_visible() and logo.evaluate("img => img.naturalWidth > 0"), name
        if name == "m18":
            assert page.inner_text("#verdict") == "Fail"
            page.click("#compare")
            assert page.inner_text("#verdict") == "Pass"
            page.select_option("#scenario", "duplicate")
            assert page.inner_text("#total") == "$96"
        if name == "m19":
            page.click("#before")
            assert "active" in page.inner_text("#access")
            page.click("#after")
            assert "Revoked" in page.inner_text("#access")
            page.click("#recheck")
            assert "Pass" in page.inner_text("#finding")
        if name == "m22":
            assert page.inner_text("#score") == "14/18"
            page.select_option("#attempt", "second")
            assert page.inner_text("#coverage").startswith("0 of 4")
            with page.expect_download() as saved:
                page.click("#export")
            result = json.loads(saved.value.path().read_bytes())
            assert result["practice"] is True and result["rows"][1]["verdict"] == "inconclusive"
        if name == "m20":
            assert page.inner_text("#unauthorized") == "$1,200"
            page.click("#guarded")
            assert page.inner_text("#unauthorized") == "$0"
            assert page.inner_text("#missed") == "1"
            with page.expect_download() as config:
                page.click("#download")
            assert json.loads(config.value.path().read_bytes()) == json.loads((ROOT / "demos/m20-month.json").read_bytes())
            page.select_option("#scenario", "early")
            page.click("#guarded")
            assert page.inner_text("#missed") == "0"
            assert page.inner_text("#completion") == "8 days"
        if name == "m15":
            assert "Practice" in page.inner_text("#mode")
            page.click("#reuse")
            assert page.inner_text("#status") == "Ready for private review"
            page.click("#blank")
            assert not page.is_checked("#consent")
        if name == "m16":
            assert page.inner_text("#verdict").strip() == "Pass"
            page.click("#run")
            assert page.inner_text("#verdict").strip() == "Fail"
            page.click("#fork")
            with page.expect_download() as saved:
                page.click("#save")
            content = saved.value.path().read_bytes()
            assert json.loads(content) == json.loads((ROOT / "demos/m16.json").read_bytes())
            page.set_input_files("#file", {"name": "trial.local.json", "mimeType": "application/json",
                                          "buffer": content})
            page.locator("#message").filter(has_text="Reopened").wait_for()
        if name == "m141":
            assert page.inner_text("#team") == "Fail"
            assert page.inner_text("#total") == "$96"
            with page.expect_download() as saved:
                page.click("#download")
            sample = json.loads(saved.value.path().read_bytes())
            rows = json.loads((ROOT / "demos/m141.json").read_bytes())["examples"][0]["rows"]
            assert sample == next(r["parent"] for r in rows if r["parent"]["schedule"] == "SBSBSBSBS")
            page.click("#fork")
            assert page.inner_text("#team") == "Pass"
            assert page.inner_text("#total") == "$48"
            page.click("#parent")
            page.click("#serial")
            assert page.inner_text("#team") == "Pass"
            page.click("#race")
            page.select_option("#fault", "none")
            assert page.locator("#order option").count() == 70
            assert page.inner_text("#team") == "Fail"
        if name == "m14":
            assert page.inner_text("#branch-verdict") == "Pass"
            with page.expect_download() as saved:
                page.click("#download")
            assert json.loads(saved.value.path().read_bytes()) == json.loads((ROOT / "demos/m14-camera.json").read_bytes())
            page.click("[data-policy=retry]")
            assert page.inner_text("#branch-verdict") == "Fail"
            page.click("[data-policy=recover]")
            page.click("[data-filter=unmatched]")
            assert page.locator("[data-operation]").count() == 1
            assert page.locator("[data-operation='kit-42:retry']").is_visible()
            page.select_option("#checkpoint", "3")
            assert page.inner_text("#branch-verdict") == "Fail"
            page.select_option("#scenario", "2")
            assert page.inner_text("#branch-verdict") == "Stopped"
            for i in (0, 1):
                assert f"request.receipts[{i}]" in page.inner_text("#mismatches")
        if name == "m13":
            assert "460 ms" in page.inner_text("#inspect")
            page.click("[data-case=missing]")
            assert page.inner_text("#verdict") == "Inconclusive"
            page.click("[data-case=duplicate]")
            page.click("#fix")
            assert "$96" in page.inner_text("#fix-result")
            page.click("[data-deadline='401']")
            assert "$48" in page.inner_text("#fix-result")
            with page.expect_download() as saved:
                page.click("#sample")
            case = saved.value.path().read_bytes()
            assert json.loads(case) == json.loads((ROOT / "demos/m13-handoff.json").read_bytes())
            visit("demos/m8.html")
            page.set_input_files("#file", {"name": "m13-handoff.json", "mimeType": "application/json",
                                           "buffer": case})
            page.get_by_text("Verified every field", exact=False).wait_for()
            assert page.inner_text("#reconcile-failed") == "1"
            page.fill("#deadline", "401")
            page.locator("#deadline").press("Tab")
            page.wait_for_function("document.getElementById('reconcile-failed').textContent === '0'")
        if name == "m121":
            saved = json.loads((ROOT / "demos/m121.json").read_text())
            for key, result in saved.items():
                page.click(f'[data-run="{key}"]')
                assert page.inner_text("#verdict").lower() == result["verdict"]
                assert page.locator("#trace li").count() == len(result["events"])
                for button, field in (("#save", "regression"), ("#input", "case")):
                    with page.expect_download() as download:
                        page.click(button)
                    assert json.loads(download.value.path().read_text()) == result[field]
            page.click('[data-mode="mcp"]')
            assert "winnilab-runner mcp" in page.inner_text("#command")
        if name == "m122":
            assert "Withdrawn" in page.inner_text("#truth")
            page.click("#rewind")
            assert "Day 8" in page.inner_text("#eventTitle")
            page.click("#compare")
            assert "day 5" in page.inner_text("#outcome")
            page.get_by_role("button", name="View Ask first").click()
            assert "fresh approval" in page.inner_text("#headline")
        if name == "m12":
            assert page.locator(".duplicate").count() == 1
            with page.expect_download() as download:
                page.click("#save")
            assert json.loads(download.value.path().read_text()) == json.loads(
                (ROOT / "demos/m12.json").read_text())
            for service, qty in (("camera", 1), ("library", 2)):
                page.click(f'[data-service="{service}"]')
                for behavior in ("normal", "stale_read", "lost_reply"):
                    page.click(f'[data-fault="{behavior}"]')
                    for policy in ("retry", "recover"):
                        page.click(f'[data-policy="{policy}"]')
                        failed = policy == "retry" and behavior != "normal"
                        assert page.locator(".duplicate").count() == (qty if failed else 0)
                        assert page.locator("#results .fail").count() == (2 if failed else 0)
                        assert "match" in page.inner_text("#match")
                        for protocol in ("http", "mcp"):
                            page.click(f'[data-protocol="{protocol}"]')
                            assert protocol.upper() in page.inner_text("#log summary")
                            page.locator("#calls summary").nth(1).click()
                            lookup = json.loads(page.locator("#calls pre").nth(1).inner_text())
                            assert ("R-1" in lookup["reply"].values()) == (behavior != "stale_read")
                page.click("#edit")
                page.fill('[name="item"]', "bad;command")
                assert page.is_disabled("#download") and not page.inner_text("#command")
                page.fill('[name="item"]', "tripod")
                page.fill('[name="stock"]', "12")
                page.fill('[name="debit"]', "rent")
                page.fill('[name="receipt"]', "slip")
                assert "--item tripod" in page.inner_text("#command")
                with page.expect_download() as download:
                    page.click("#download")
                custom = json.loads(download.value.path().read_text())
                assert custom["state"]["tripod"] == 12
                assert custom["tools"]["rent"]["reply"]["slip"] == "receipt"
                page.keyboard.press("Escape")
            page.set_viewport_size({"width": 320, "height": 800})
            page.click("#log summary")
            fits()
            page.click("#edit")
            assert page.locator("dialog").evaluate("d => d.scrollWidth <= d.clientWidth")
            page.keyboard.press("Escape")
        if name == "m11":
            assert "2 reservations" in page.inner_text("#pair")
            page.click("#prev")
            assert "request" in page.inner_text("#step").lower()
            page.click("#next")
            assert "R-2" in page.inner_text("#why")
            with page.expect_download() as download:
                page.click("#save")
            assert json.loads(download.value.path().read_text()) == json.loads(
                (ROOT / "demos/m11.json").read_text())
            for sdk in ("adk", "openai", "anthropic"):
                page.click(f'[data-sdk="{sdk}"]')
                page.click('[data-test="delayed_reply"]')
                page.select_option("#delay", "100 ms")
                assert page.locator(".pass").count() == 2
                page.select_option("#delay", "101 ms")
                assert page.locator(".fail").count() == 1
                page.select_option("#attempt", "2")
                assert page.inner_text("#pair").count("Inconclusive") == 2
                page.click('[data-test="lost_reply"]')
                page.click('[data-policy="safe"]')
                assert "Retry" not in page.inner_text("#trace")
                page.click("#setup")
                with page.expect_download() as config:
                    page.click("#download")
                case = json.loads(config.value.path().read_text())
                assert case["agent"] == f"agents11.{sdk}_app:run"
                assert case["kwargs"] == {"policy": "safe"}
                assert "delay_ms" not in case["fault"]
                page.click("#custom")
                page.fill("#entry", "bad:run; echo fail")
                assert page.is_disabled("#copy") and "echo" not in page.inner_text("#initCommands")
                page.fill("#entry", "ferry:book")
                assert page.inner_text("#initCommands").splitlines()[0] == (
                    "winnilab-connect init ferry:book --fault lost_reply &&")
                assert not page.is_disabled("#copy")
                page.click("#manual")
                assert page.input_value('[name="agent"]') == "ferry:book"
                page.fill('[name="agent"]', "")
                assert page.locator("#download").is_disabled()
                page.fill('[name="agent"]', "ferry:book")
                with page.expect_download() as mapped:
                    page.click("#download")
                app = json.loads(mapped.value.path().read_text())
                assert app["agent"] == "ferry:book" and app["kwargs"] == {}
                page.keyboard.press("Escape")
                fits()
            page.click('[data-test="delayed_reply"]')
            page.select_option("#delay", "101 ms")
            page.select_option("#attempt", "2")
            page.click("#setup")
            page.click("#custom")
            assert "--fault delayed_reply --attempt 2 --delay-ms 101" in page.inner_text("#initCommands")
            page.set_viewport_size({"width": 320, "height": 800})
            assert page.locator("#dialog").evaluate("d => d.scrollWidth <= d.clientWidth")
            page.keyboard.press("Escape")
            page.set_viewport_size({"width": 1360, "height": 900})
            page.set_input_files("#file", ROOT / "demos/m11.json")
            page.get_by_text("Unverified local", exact=False).wait_for()
            page.click("#close")
        if name == "m7":
            page.click("#beyond")
            assert page.inner_text("#reconcile-status") == "Fail"
            page.click("#longer")
            assert page.inner_text("#shared-status") == "Pass"
        if name == "m8":
            page.click("#first-failure")
            assert page.input_value("#arrival") == "560" and page.inner_text("#status") == "Fail"
            page.click("#fix")
            assert page.inner_text("#reconcile-failed") == "0"
            assert page.inner_text("#status") == "Pass"
        if name == "m9":
            assert "$396" in page.inner_text("#outcomes") and "Reuse" in page.inner_text("#detail")
            page.click("#prev")
            assert "Retry" in page.inner_text("#detail")
            page.click("#jump")
            assert "Reuse" in page.inner_text("#detail")
            page.click("#muse")
            assert "Day 15" in page.inner_text("#detail") and "Ask" in page.inner_text("#detail")
            for sdk in ("adk", "anthropic", "openai"):
                page.click("#" + sdk)
                page.select_option("#fault", "Late arrival")
                assert "Fail" in page.inner_text("#outcomes")
                page.get_by_label("Exactly one booking").uncheck()
                assert "Fail" not in page.inner_text("#outcomes")
                page.click("#all")
                assert "Fail" in page.inner_text("#outcomes")
                page.click("#connect")
                assert f"bring[{sdk}]" in page.inner_text("#command")
                page.keyboard.press("Escape")
            page.click("#poppy")
            with page.expect_download() as info:
                page.click("#export")
            assert info.value.path().read_bytes() == (ROOT / "demos/m9.json").read_bytes()
        if name == "m10":
            assert "2 / 7 passed" in page.inner_text("#tally")
            assert "$396" in page.inner_text("#comparison")
            page.click("#nextFail")
            assert page.inner_text("#caseName") == "Terms change"
            assert "Approve current terms" in page.inner_text("#checks")
            page.click("#candidate")
            assert "7 / 7 passed" in page.inner_text("#tally")
            page.click("#events summary")
            assert "Reapprove" in page.inner_text("#logs")
            page.click("#events summary")
            for target, total in (("muse", 4), ("adk", 8), ("openai", 8), ("anthropic", 8)):
                page.click("#" + target)
                page.click("#candidate")
                assert f"{total} / {total} passed" in page.inner_text("#tally")
                fits()
            page.click("#poppy")
            with page.expect_download() as info:
                page.click("#save")
            expected_report = (ROOT / "demos/m10.json").read_bytes()
            assert info.value.path().read_bytes() == expected_report
            page.click("#start")
            with page.expect_download() as kit:
                page.click("#download")
            with ZipFile(kit.value.path()) as zipfile:
                assert set(zipfile.namelist()) == {"policy.py", "test_policy.py", "README.md"}
            page.keyboard.press("Escape")
            page.set_input_files("#file", ROOT / "demos/m10.json")
            page.get_by_text("Matches this demo", exact=False).wait_for()
            report = json.loads(expected_report)
            report["trial"][1]["summary"] = "Stale result"

            def upload(data, filename):
                page.set_input_files("#file", {"name": filename, "mimeType": "application/json",
                                               "buffer": json.dumps(data).encode()})

            upload(report, "stale.json")
            page.get_by_text("Could not open this report", exact=False).wait_for()
            local = dict(format="winnilab.local/1", target="poppy", trial=report["baseline"])
            upload(local, "before.json")
            page.get_by_text("before.json", exact=False).first.wait_for()
            assert page.locator("#save").is_hidden()
            local["trial"] = report["trial"]
            upload(local, "after.json")
            page.get_by_text("after.json", exact=False).first.wait_for()
            assert page.locator("#usePrior").is_checked()
            assert "Unverified" in page.inner_text("#explanation")
            page.locator("#usePrior").uncheck()
            assert page.text_content("#reference") == "Baseline"
            local["trial"].pop()
            upload(local, "incomplete.json")
            page.get_by_text("Could not open this report", exact=False).wait_for()
    browser.close()
assert not errors, errors
print("Passed: architecture optimization, connect any agent, production environment, enterprise agent economics, real agent, trace simulation, trace import, swarm, workflow and PR labs, five guided agent lessons, 54 support setups, camera decisions and Python shortcuts, 5 viewport sizes, 27 tutorials, 12 retry checks, 28 standalone demo pages, M24 preview, forks and downloads")
