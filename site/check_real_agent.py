"""Exercise the guided shopper, report validation and the exact local download."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.parse import urljoin
from zipfile import ZipFile


def check_real_agent(browser, root):
    page = browser.new_page(offline=root.startswith("file:"), reduced_motion="reduce")
    page.set_default_timeout(8000)
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))

    def click(selector):
        page.click(selector)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), selector

    def advance(n):
        click("#next")
        page.wait_for_selector(f'#lesson[data-step="{n}"]')

    def download(selector):
        with page.expect_download() as saved:
            click(selector)
        return saved.value.path().read_bytes()

    def upload(data, success=True):
        page.set_input_files("#file", {"name": "test.json", "mimeType": "application/json", "buffer": data})
        message = "Four cases loaded" if success else "Use a complete JSON report"
        page.locator("#hint", has_text=message).wait_for()

    for width in (320, 390, 820, 1280):
        page.set_viewport_size({"width": width, "height": 840})
        page.goto(urljoin(root, "index.html"))
        page.click(".real-link" if width < 740 else '#developers a[href="real-agent.html"]')
        # A remote navigation can commit before the deferred lesson script runs.
        page.wait_for_selector('#lesson[data-step="0"]')
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        advance(1)
        click('[value="reply"]')
        click("#next")
        assert page.locator("#lesson").get_attribute("data-step") == "1"
        click('[value="both"]')
        advance(2)
        advance(3)
        advance(4)
        assert "2 of 4" in page.inner_text("#title")
        assert "Store issued R-2" in page.inner_text("#timeline")
        click('[data-case="2"]')
        assert "reused R-1" in page.inner_text("#timeline")
        click('[data-case="3"]')
        assert "Earlier worker" in page.inner_text("#timeline")
        advance(5)
        for selector, expected in (("#first", 3), ("#fixed", 4), ("#first", 3), ("#first", 4)):
            click(selector)
            assert page.is_disabled("#next")
            click("#rerun")
            assert f"{expected} of 4 after" in page.inner_text("#preview")
        advance(6)
        before, after = download("#save-before"), download("#save-after")
        click("summary")
        assert b"python check_agent.py example:repaired" in download("#yaml")
        advance(2)
        assert "bridge.py" in page.inner_text("#controls")
        click("#restart")
        click('[value="yes"]')
        assert page.is_checked('[value="sample"]')

    page.goto(urljoin(root, "build.html"))
    href = page.locator('#finish a[href="real-agent.html#shopper"]').get_attribute("href")
    page.goto(urljoin(root, href))
    assert page.is_checked('[value="shopper"]')
    advance(1)
    click('[value="both"]')
    advance(2)
    page.select_option("#os", "py -3.13")
    assert "py -3.13 --version" in page.inner_text("#controls")
    archive = download('a[download]')
    # Never execute remote content. Only run our locally built, reviewed kit.
    local = Path(__file__).resolve().parents[1] / "dist/site/winnilab-test.zip"
    assert archive == local.read_bytes()
    advance(3)
    assert page.is_disabled("#next") and "bridge:run" in page.inner_text("#controls")
    forged = json.loads(before)
    forged["runs"][1]["verdict"] = "pass"
    for invalid in [b"{}", b"x"*65537, json.dumps(forged).encode(), before.replace(b"R-2", b"<script>")]:
        upload(invalid, False)
        assert page.is_disabled("#next")
    with TemporaryDirectory() as folder:
        work = Path(folder)
        with ZipFile(local) as bundle:
            bundle.extractall(work)

        def run(agent, filename, code):
            proc = subprocess.run([sys.executable, "-B", "check_agent.py", agent, "--report", filename],
                                  cwd=folder, capture_output=True, timeout=30)
            assert proc.returncode == code, (proc.stdout, proc.stderr)
            return (work / filename).read_bytes()

        scout = (Path(__file__).parent / "playground/shopper.py").read_text(encoding="utf-8")
        (work / "my_agent.py").write_text(scout, encoding="utf-8")
        initial = run("bridge:run", "first.json", 1)
        assert run("bridge:run", "first.json", 2) == initial
        upload(initial)
        advance(4)
        assert "3 of 4" in page.inner_text("#title") and "Earlier worker" in page.inner_text("#timeline")
        advance(5)
        repair = "    receipt = find_order()\n    if receipt is None:\n        receipt = checkout()"
        assert page.text_content("#controls pre") == repair
        updated = scout.replace("    receipt = checkout()", repair, 1)
        (work / "my_agent.py").write_text(updated, encoding="utf-8")
        upload(run("bridge:run", "changed.json", 0))
        assert "4 of 4 after" in page.inner_text("#preview")
        click("#restart")
        click('[value="yes"]')
        click('[value="own"]')
        advance(1)
        click('[value="both"]')
        advance(2)
        page.fill("#entry", "bad name; echo")
        click("#next")
        assert "desk:run" in page.inner_text("#hint")
        page.fill("#entry", "desk:buy")
        advance(3)
        assert "desk:buy" in page.inner_text("#controls")
        (work / "desk.py").write_text(
            'async def buy(**tools):\n    print("private text")\n'
            '    return tools["checkout"](tools["order"], tools["item"], tools["qty"])\n', encoding="utf-8")
        own = run("desk:buy", "desk.json", 1)
        assert b"private text" not in own
        upload(own)
        advance(4)
        assert "Incomplete" in page.inner_text("#cases")
        advance(5)
        upload(after)
        advance(6)
        click("summary")
        assert b"python check_agent.py desk:buy" in download("#yaml")
    page.close()
    assert not errors, errors
