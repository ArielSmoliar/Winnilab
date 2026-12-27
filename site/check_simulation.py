"""Check the guided replay, receipts, generated scenarios and offline runner."""
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from urllib.parse import urljoin


EXAMPLE = Path(__file__).resolve().parents[1] / "labs/evidence/examples/incident"


def check_runner(script, saved):
    """Only execute scripts from our own local build."""
    with TemporaryDirectory() as tmp:
        check = Path(tmp, "check-retry.cjs")
        check.write_text(script, encoding="utf-8")
        passed = subprocess.run(["node", check], capture_output=True, text=True, check=True)
        assert passed.stdout.count("Pass") == 4
        config = Path(tmp, "settings.json")
        config.write_text(json.dumps(dict(saved, policy="repeat")), encoding="utf-8")
        failed = subprocess.run(["node", check, config], capture_output=True, text=True)
        assert failed.returncode == 1 and "Your case Duplicate" in failed.stdout


def check_simulation(browser, root):
    local = root.startswith("file:")
    page = browser.new_page(offline=local, reduced_motion="reduce")
    page.set_default_timeout(8000)
    errors, requests = [], []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(urljoin(root, "index.html"))
    page.click(".simulation-link")
    page.wait_for_selector('[name="source"]')
    page.on("request", lambda req: requests.append(req.url) if req.url.startswith("http")
            and req.resource_type not in ("font", "image", "stylesheet", "script") else None)

    def advance(n):
        page.click("#next")
        page.wait_for_selector(f'#lesson[data-step="{n}"]')
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

    def download(selector):
        with page.expect_download() as event:
            page.click(selector)
        return event.value.path().read_text(encoding="utf-8")

    def upload(selector, data):
        page.set_input_files(selector, {"name": "input.json", "mimeType": "application/json",
                                        "buffer": json.dumps(data).encode()})

    def restart(mode):
        page.click("#restart")
        page.click('[value="yes"]')
        page.check(f'[name="source"][value="{mode}"]')

    page.set_viewport_size({"width": 320, "height": 840})
    advance(1)
    assert "refund.send" in page.inner_text("#chain")
    advance(2)
    assert "$96" in page.inner_text(".receipt")
    advance(3)
    page.locator("#cursor").press("End")
    assert "$96" in page.inner_text("#balance")
    page.click("#prev")
    assert "$48" in page.inner_text("#balance") and "110 ms" in page.inner_text("#event")
    page.click("#forward")
    assert "560 ms" in page.inner_text("#event")
    advance(4)
    assert "Pass" in page.inner_text("#trial")
    page.fill("#lifetime", "450")
    assert "Duplicate" in page.inner_text("#trial")
    page.fill("#lifetime", "451")
    assert "Pass" in page.inner_text("#trial")
    page.fill("#lifetime", "1000")
    page.check('[value="wait"]')
    page.fill("#wait", "460")
    assert "skips the retry" in page.inner_text("#trial")
    page.fill("#wait", "459")
    assert "Duplicate" in page.inner_text("#trial")
    page.fill("#wait", "500")
    page.check('[value="key"]')
    advance(5)
    assert page.locator("#scores tbody td:last-child").all_text_contents() == ["1/4", "0/4", "2/4", "3/4", "4/4"]
    page.fill("#deadline", "109")
    assert "Late reply" in page.inner_text("#cases")
    page.fill("#deadline", "110")
    page.fill("#late", "1110")
    assert "Duplicate" in page.inner_text("#cases")
    page.fill("#late", "1109")
    page.click('[data-strategy="stop"]')
    page.locator("#cases summary").nth(1).click()
    assert "No effect" in page.inner_text("#cases")
    page.click('[data-strategy="key"]')
    advance(6)
    saved = json.loads(download("#save"))
    assert saved["first"] == 560 and saved["late"] == 1109
    page.click("#controls summary")
    script = download("#script")
    assert "retrySimulation" in script and "credit-7821" not in script
    if local and shutil.which("node"):
        check_runner(script, saved)

    page.set_viewport_size({"width": 1280, "height": 840})
    restart("saved")
    upload("#file", dict(saved, policy="<img>"))
    page.wait_for_selector("#hint:not(:empty)")
    assert "saved simulation" in page.inner_text("#hint")
    upload("#file", dict(saved, private="SECRET"))
    page.wait_for_selector("#loaded:not(:empty)")
    advance(5)
    assert page.input_value("#late") == "1109"
    advance(6)
    assert json.loads(download("#save")) == saved

    restart("local")
    page.set_input_files("#file", EXAMPLE / "trace.json")
    page.wait_for_selector("#loaded:not(:empty)")
    advance(1)
    advance(1)
    assert "confirm" in page.inner_text("#hint")
    page.check("#mapped")
    advance(2)
    assert "unknown" in page.inner_text("#preview")
    ledger = json.loads((EXAMPLE / "ledger.json").read_text(encoding="utf-8"))
    for invalid, message in [
        (dict(ledger, complete=False), "complete record"),
        (dict(ledger, operation_id="unrelated"), "operation IDs"),
        (dict(ledger, commits=ledger["commits"] * 2), "complete record"),
        (dict(ledger, commits=[dict(ledger["commits"][1], receipt="unrelated")]), "matching receipt"),
        (dict(ledger, commits=[dict(ledger["commits"][1], at_ms=120)]), "matching receipt"),
        (dict(ledger, commits=[dict(ledger["commits"][1], amount_cents=13)]), "amounts"),
    ]:
        upload("#ledger", invalid)
        page.wait_for_function("s => document.querySelector('#hint').textContent.includes(s)", arg=message)
        assert page.locator(".receipt").count() == 0
    upload("#ledger", dict(ledger, commits=ledger["commits"][1:]))
    page.wait_for_selector(".receipt")
    assert "$48" in page.inner_text(".receipt")
    upload("#ledger", ledger)
    page.wait_for_function("() => document.querySelector('.receipt')?.textContent.includes('$96')")
    advance(3)
    page.click("#end")
    assert "$96" in page.inner_text("#balance")

    restart("local")
    page.click("#pasteBox summary")
    page.fill("#paste", "name,start_ms,end_ms,status,trace_id\nread,0,1,ok,A\n"
              "<img src=x>,1,31.5,timeout,B\nSECRET,36,49,ok,B")
    advance(1)
    assert page.input_value("#run") == "1"
    assert "SECRET" not in page.inner_text("#chain")
    page.click("#names")
    assert "<img src=x>" in page.inner_text("#chain") and not page.locator("#chain img").count()
    page.select_option("#run", "0")
    advance(1)
    assert "different calls" in page.inner_text("#hint")
    page.select_option("#run", "1")
    page.check("#mapped")
    advance(2)
    advance(2)  # Require an explicit business outcome for arbitrary traces.
    page.select_option("#action", "message")
    page.select_option("#fate", "lost")
    advance(3)
    assert "assumptions" in page.inner_text("#controls")
    advance(3)
    assert "This case passed" in page.inner_text("#meaning")
    for n in (4, 5, 6):
        advance(n)
    data = download("#save")
    assert "SECRET" not in data and "<img" not in data
    spec = json.loads(data)
    assert spec["first"] is None and spec["timeout"] == 30.5 and spec["reply"] == 48
    assert spec["action"] == "message" and spec["cents"] == 0
    assert not errors and not requests, (errors, requests)
    page.close()
