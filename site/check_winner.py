"""Test the next guide from the homepage and from the comparison brief."""
import json
import subprocess
import sys
from tempfile import TemporaryDirectory
from pathlib import Path
from urllib.parse import urljoin


def check_winner(browser, root):
    page = browser.new_page(offline=root.startswith("file:"), reduced_motion="reduce")
    page.set_default_timeout(7000)
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.goto(urljoin(root, "index.html#playground"))
    assert page.locator(".winner-link").count() == 1, "Missing path to the new-case test"
    page.locator(".winner-link").press("Enter")
    page.wait_for_selector("#lesson[data-step='0']")
    assert "Test the winning setup" in page.inner_text("h1")

    def advance(n):
        page.locator("#next").press("Enter")
        page.wait_for_selector(f"#lesson[data-step='{n}']")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), n

    def download(selector):
        with page.expect_download() as event:
            page.locator(selector).press("Enter")
        return event.value.path().read_text(encoding="utf-8")

    def supply(selector, obj, valid=True):
        page.set_input_files(selector, {"name": "setup.json", "mimeType": "application/json",
                                        "buffer": json.dumps(obj).encode()})
        page.wait_for_selector("#next:enabled" if valid else "#hint:not(:empty)")
        assert page.is_disabled("#next") == (not valid)

    def reset():
        page.locator("#restart").press("Enter")
        page.locator("button[value=yes]").press("Enter")
        page.wait_for_selector("#lesson[data-step='0']")

    for width in (320, 820, 1360):
        page.set_viewport_size({"width": width, "height": 860})
        assert "12/12" in page.inner_text("#preview")
        advance(1)
        advance(2)
        assert page.is_hidden("#back")
        assert page.is_disabled("#path button:nth-child(2)")
        advance(3)
        assert "$96.00" in page.inner_text("#preview")
        page.click("#rewind")
        page.click("#advance")
        assert "No reply" in page.inner_text("#preview") and "$48.00" in page.inner_text("#preview")
        page.select_option("#example", "3")
        assert "Correct" in page.inner_text("#preview")
        advance(4)
        assert "3 / 6" in page.inner_text("#preview")
        advance(5)
        page.check('input[value="all"]')
        assert "Think about" in page.inner_text("#preview")
        advance(6)
        advance(7)
        page.locator("#preview summary").press("Enter")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert "6 / 6" in page.inner_text("#preview")
        if width == 320:
            text = download("#brief")
            assert "Final without ID · Hold · 0 / 6" in text
            assert "Final with ID · Passed this set · 6 / 6" in text
            rows = download("#export").splitlines()
            assert len(rows) == 19 and ",Duplicate,2," in rows[1] and ",Correct,1," in rows[13]
            page.click("#back")
            advance(7)
            assert text == download("#brief")
        reset()

    # Carry a price edit and a non-default route forward, then restore from disk.
    page.goto(urljoin(root, "compare-agents.html"))
    advance(1)
    advance(2)
    page.fill("#priceA", "17")
    for n in range(3, 7):
        advance(n)
    page.select_option("#route-refund", "A")
    advance(7)
    saved = json.loads(download("#savePlan"))
    page.locator("#retest").press("Enter")
    assert "11/12" in page.inner_text("#preview")
    advance(1)
    page.click("summary")
    assert "17" in page.inner_text("#preview")
    page.goto(urljoin(root, "test-winner.html"))
    page.check('input[value="file"]')
    for invalid in ({"cases": []}, {**saved, "route": {"refund": "X"}},
                    {**saved, "cases": ["refund/slow_record"]},
                    {**saved, "prices": {**saved["prices"], "review": -1}}):
        supply("#setupFile", invalid, False)
    supply("#setupFile", saved)
    assert "11/12" in page.inner_text("#preview")
    reset()

    # Start from a real comparison in Python mode with only one task.
    page.goto(urljoin(root, "compare-agents.html"))
    page.check('input[value="local"]')
    advance(1)
    page.check('input[value="csv"]')
    page.set_input_files("#csv", {"name": "cases.csv", "mimeType": "text/csv",
                                  "buffer": b"task,condition\nrefund,normal\n"})
    page.wait_for_selector("#next:enabled")
    advance(2)
    advance(3)
    original = dict(format="winnilab-pair/1", source="starter", cases=["refund/normal"],
                    pairs=[[["send", "finish"], ["send", "finish"]]])
    supply("#pair", original)
    for n in range(4, 8):
        advance(n)
    setup = json.loads(download("#savePlan"))
    page.click("#retest")
    advance(1)
    advance(2)
    template = (Path(__file__).parent / "playground/compare_agents.py").read_text(encoding="utf-8")

    def runner(conditions, custom=False):
        cases = ["refund/" + c for c in conditions]
        code = download("#runnerFile")
        # Never execute a downloaded file without matching the trusted source.
        assert code == template.replace("__MATCHED_CASES__", json.dumps(cases, separators=(",", ":")))
        with TemporaryDirectory() as folder:
            path = Path(folder)
            (path / "compare_agents.py").write_text(code, encoding="utf-8")
            args = [sys.executable, "compare_agents.py"]
            if custom:
                args.append("--custom")
                (path / "agent_a.py").write_text("def decide(view): return 'finish'\n")
                (path / "agent_b.py").write_text("async def decide(view): return 'review'\n")
            subprocess.run(args, cwd=path, capture_output=True, check=True, timeout=60)
            report = json.loads((path / "pair.json").read_text(encoding="utf-8"))
            if not custom:
                assert page.evaluate("""d=>JSON.stringify(Matched.run(d.cases,d))===
                    JSON.stringify(Matched.run(d.cases))""", report)
            return report

    sets = [["slow_record", "two_drops"],
            ["long_record", "drop_reply", "long_record_once", "drop_reply_once"]]
    early = runner(sets[0])
    supply("#pair", original, False)
    supply("#pair", {**early, "source": "custom"}, False)
    supply("#pair", early)
    for n in range(3, 7):
        advance(n)
    late = runner(sets[1])
    supply("#pair", early, False)
    supply("#pair", late)
    advance(7)
    assert "2 / 2" in page.inner_text("#preview")

    page.goto(urljoin(root, "test-winner.html"))
    page.check('input[value="file"]')
    setup["report"]["source"] = "custom"
    supply("#setupFile", setup)
    advance(1)
    advance(2)
    missing = runner(sets[0], custom=True)
    missing["pairs"][0][0] = None
    supply("#pair", missing)
    advance(3)
    assert "No result" in page.inner_text("#preview")
    for n in range(4, 7):
        advance(n)
    supply("#pair", runner(sets[1], custom=True))
    advance(7)
    assert "Incomplete evidence" in page.inner_text("#instructions")
    assert "missing 1" in download("#brief")
    assert ",No result,," in download("#export")
    page.close()
    assert not errors, errors
