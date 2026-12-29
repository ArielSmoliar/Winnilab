"""Check the exact shipped kit and the beginner's browser and local paths."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.parse import urljoin
from zipfile import ZipFile


def check_kit():
    # Never run an archive downloaded from a public website.
    path = Path(__file__).resolve().parents[1] / "dist/site/winnilab-connect.zip"
    with TemporaryDirectory() as directory, ZipFile(path) as archive:
        archive.extractall(directory)
        folder = Path(directory)

        def run(status, *args):
            result = subprocess.run([sys.executable, "-B", "connect_agent.py", *args],
                                    cwd=directory, timeout=30, capture_output=True)
            assert result.returncode == status, (args, result.stdout, result.stderr)

        for mode in ("python", "rest"):
            run(1, mode, "refund")
            run(0, mode, "refund", "--repair")
        run(2, "rest", "booking", "--target", "https://example.invalid/pay")
        run(2, "rest", "booking", "--target", "http://127.0.0.1:8000/decide?key=secret")
        run(2, "python", "refund", "--target", "my_agent:decide", "--repair")
        args = ("python", "booking", "--target", "my_agent:decide", "--out")
        run(1, *args, "before.json")
        before = json.loads((folder / "before.json").read_text(encoding="utf-8"))
        assert before["runs"]["lost_reply"] == ["send", "send", "finish"]
        run(2, *args, "before.json")
        agent = folder / "my_agent.py"
        agent.write_text("from starters import policy\n"
                         "async def decide(view):\n"
                         "    return {'action': policy(view, True), 'private': 'omit-me'}\n",
                         encoding="utf-8")
        run(0, *args, "after.json")
        raw = (folder / "after.json").read_text(encoding="utf-8")
        assert "omit-me" not in raw
        after = json.loads(raw)
        assert after["runs"]["lost_request"] == ["send", "check", "check", "send", "finish"]
        agent.write_text("def decide(view): return 'bad action'\n", encoding="utf-8")
        run(2, *args, "invalid.json")
        assert not (folder / "invalid.json").exists()
        agent.write_text("def decide(view): return 'check'\n", encoding="utf-8")
        run(1, *args, "loop.json")
        assert len(json.loads((folder / "loop.json").read_text())["runs"]["normal"]) == 8
        return before, after


def check_connect_any(browser, root):
    before, after = check_kit()
    page = browser.new_page(offline=root.startswith("file:"), reduced_motion="reduce")
    page.set_default_timeout(8000)
    errors, outbound = [], []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.on("request", lambda req: outbound.append(req.url) if req.resource_type in
            ("xhr", "fetch", "websocket", "ping") else None)

    def advance(n):
        page.click("#next")
        page.wait_for_selector(f'#lesson[data-step="{n}"]')
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

    def download(selector):
        with page.expect_download() as event:
            page.click(selector)
        return event.value.path().read_bytes()

    def upload(report, valid=True):
        page.set_input_files("#file", {"name": "report.json", "mimeType": "application/json",
                                       "buffer": json.dumps(report).encode()})
        page.locator("#hint", has_text="Four cases loaded" if valid else "Choose a complete").wait_for()
        assert page.is_enabled("#next") == valid

    for width, task in ((320, "refund"), (820, "message"), (1360, "booking")):
        page.set_viewport_size({"width": width, "height": 800})
        page.goto(urljoin(root, "index.html#playground"))
        page.click(".connect-link" if width < 800 else '#developers a[href="connect-any.html"]')
        page.wait_for_selector('#lesson[data-step="0"]')
        advance(1)
        page.check(f'[value="{task}"]')
        advance(2)
        page.check('[value="unknown"]')
        assert "Exactly" in page.inner_text("#answer")
        advance(3)
        page.click("#try")
        assert "Recorded #1" in page.inner_text("#timeline")
        advance(4)
        assert page.is_disabled("#next")
        page.click("#run")
        assert "3 of 4 passed" in page.inner_text("#preview")
        advance(5)
        assert "Recorded #2" in page.inner_text("#timeline")
        page.click('[data-case="3"]')
        assert "Permission respected" in page.inner_text("#preview")
        advance(6)
        page.check('[value="1"]')
        assert "3 passed before, 3 now" in page.inner_text("#preview")
        page.check('[value="2"]')
        advance(7)
        report = json.loads(download("#save"))
        assert report["task"] == task and len(report["cases"]) == 4
        assert [c["after"]["effects"] for c in report["cases"]] == [1, 1, 1, 0]
        assert all(c["after"]["ok"] for c in report["cases"])
        advance(0)
        assert page.is_checked('[value="local"]')

    page.set_viewport_size({"width": 390, "height": 844})
    for mode in ("rest", "mcp", "langgraph", "openai", "adk", "crewai", "python"):
        page.select_option("#mode", mode)
        advance(1)
        page.check('[value="booking"]')
        advance(2)
        page.check('[value="win"]')
        assert "py -3.12" in page.inner_text("#preview")
        if mode == "python":
            assert download('a[download]').startswith(b"PK")
        advance(3)
        page.check('[value="custom"]')
        advance(4)
        assert f"connect_agent.py {mode} booking --target" in page.inner_text("#controls")
        if mode != "python":
            page.click("#path button:first-child")

    upload(before)
    for bad in (dict(before, task="message"), dict(before, mode="rest"),
                dict(before, source="starter"), dict(before, extra="secret"),
                dict(before, runs={**before["runs"], "denied": ["stop", "send"]}),
                dict(before, runs={**before["runs"], "denied": ["<script>"]}),
                dict(before, runs={**before["runs"], "normal": ["check"] * 9})):
        upload(bad, False)
    upload(before)
    advance(5)
    advance(6)
    upload(after)
    advance(7)
    assert "All four checks passed" in page.inner_text("#title")
    assert "--target my_agent:decide" in page.inner_text("#controls")
    assert "--repair" not in page.inner_text("#controls")
    page.click("#restart")
    page.click('[value="yes"]')
    page.wait_for_selector('[value="practice"]:checked')
    assert not errors and not outbound, (errors, outbound)
    page.close()
