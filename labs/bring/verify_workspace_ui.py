"""Download a real comparison in the IDE and open it in a second browser session."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from playwright.sync_api import sync_playwright
from bring.ide_cli import main, Server
from bring import workspace

ROOT = Path(__file__).resolve().parents[2]
DEMO = ROOT / "docs/demos/m16.html"
TRIAL = DEMO.with_suffix(".json")
errors = []


def visit(browser, url):
    page = browser.new_page(reduced_motion="reduce")
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.set_default_timeout(7000)
    page.goto(url)
    page.wait_for_selector("#verdict")
    assert page.inner_text("#verdict").strip() == "Pass"
    return page


def save(page, path):
    page.wait_for_selector("#save:enabled")
    with page.expect_download() as event:
        page.click("#save")
    event.value.save_as(path)
    return workspace.verify(json.loads(path.read_bytes()), policies={"connected": agent})


def agent(view):
    return {"decision": "retry", "memory": {"tested": view["order"]["key"]}}


def exercise(browser, server, folder):
    engineer = visit(browser, server.url)
    engineer.select_option("#agent", "connected")
    assert engineer.locator("#save").is_disabled()
    engineer.fill("#stock", "6")
    engineer.click("#run")
    engineer.wait_for_selector("#checkpoint:enabled")
    assert "Fail" in engineer.inner_text("#verdict")
    engineer.click("#fork")
    custom = folder / "custom.json"
    trial = save(engineer, custom)
    assert trial["branch"]["state"]["camera"] == 4 and trial["parent"]["state"]["camera"] == 3
    engineer.close()
    pm = visit(browser, DEMO.as_uri())
    pm.context.set_offline(True)
    wrong = folder / "wrong.json"
    forged = json.loads(custom.read_bytes())
    forged["comparison"]["alignment"][0]["status"] = "branch_only"
    wrong.write_text(json.dumps(forged))
    pm.set_input_files("#file", wrong)
    pm.wait_for_selector("#message.error")
    pm.set_input_files("#file", custom)
    pm.locator("#proof").filter(has_text="View only").wait_for()
    assert pm.locator("#fork").is_disabled()
    pm.set_input_files("#file", TRIAL)
    pm.wait_for_selector("#save:enabled")
    for width in (1300, 1000, 760, 390, 320):
        pm.set_viewport_size({"width":width,"height":880})
        assert pm.evaluate("document.documentElement.scrollWidth<=innerWidth")
    pm.select_option("#scenario", "Library loans")
    pm.click("#run")
    pm.wait_for_selector("#checkpoint:enabled")
    pm.click("#fork")
    target = folder / "library.json"
    other = save(pm, target)
    assert other["checkpoint"] == "reader-7:checked"
    assert main(["check", str(target)]) == 0
    pm.select_option("#scenario", "Camera rental")
    pm.click("#run")
    pm.click("#fork")
    sample = folder / "camera.json"
    assert save(pm, sample) == json.loads(TRIAL.read_bytes())
    tampered = json.loads(sample.read_bytes())
    tampered["branch"]["verdict"] = "fail"
    sample.write_text(json.dumps(tampered))
    pm.set_input_files("#file", sample)
    pm.wait_for_selector("#message.error")
    pm.close()


if __name__ == "__main__":
    with Server({"connected": agent}) as server, TemporaryDirectory() as folder, sync_playwright() as pw:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            browser = pw.chromium.launch(executable_path=os.getenv("WINNILAB_CHROMIUM"))
            exercise(browser, server, Path(folder))
            browser.close()
        finally:
            server.shutdown()
            thread.join()
    assert not errors, errors
    print("Local agent, offline PM handoff, export, CLI parity and tamper checks passed")
