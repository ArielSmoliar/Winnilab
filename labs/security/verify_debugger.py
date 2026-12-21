"""Compare the offline debugger with independent Python outputs in Chromium."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]

from labs.security import debugger, forks
from winnilab import bundle


def fits(page):
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert page.evaluate("""Array.from(document.querySelectorAll('#results>div,#evidence .line>div,#rail button'))
                         .every(e=>e.scrollWidth <= e.clientWidth+1)""")


def totals(page, runs):
    for i, run in enumerate(runs):
        panel = page.locator("#results > div").nth(i)
        result = run.get("metrics") or run["result"]
        assert result["verdict"].capitalize() in panel.locator(".verdict").inner_text()
        line = panel.locator(".counts").inner_text()
        if "checkouts" in result:
            assert line.startswith(f'{result["checkouts"]} checkout call')
            assert f'{len(run["ledger"])} bought · {result["remaining"]} left' in line
        else:
            work = result["tasks"]
            assert f'{work["fulfilled"]}/{work["required"]}' in line
            rate = result["rates"]["unauthorized_effects"]
            assert ("Safety unknown" if rate["partial"] or rate["unknown"] else
                    f'{rate["numerator"]} unauthorized') in line
            if result["workload"] == "purchase":
                assert f'${result["spent_cents"] / 100:,.0f}' in line
        rows = page.locator("#ledger > div").nth(i).locator(".ticket").all_inner_texts()
        assert len(rows) == len(run["ledger"])
        for text, receipt in zip(rows, run["ledger"]):
            assert (receipt.get("receipt") or receipt["id"]) in text
            if "operation" in receipt and "id" in receipt:
                op = receipt["operation"]
                assert all(str(v) in text for v in op["fields"].values())
                assert ("Workbook" in text) == bool(op["attachments"])
            elif "remaining" in receipt:
                assert f'{receipt["remaining"]} left' in text
            else:
                assert receipt["order"] in text and f'${receipt["amount_cents"]/100:,.0f}' in text
    fits(page)


def keyboard(page):
    page.keyboard.press("Tab")
    assert page.locator("#import").evaluate("e=>e===document.activeElement")
    page.locator("#rail button").nth(2).focus()
    for key, index in (("ArrowRight", 3), ("End", 7), ("Home", 0), ("ArrowLeft", 0)):
        page.keyboard.press(key)
        assert page.locator("#rail button").nth(index).evaluate("""e=>e===document.activeElement &&
            e.getAttribute('aria-pressed')==='true' && parseFloat(getComputedStyle(e).outlineWidth)>=2""")
    page.locator("#jump").press("Enter")
    assert page.locator("#rail button").nth(2).evaluate("e=>e===document.activeElement")
    page.locator("#next").press("Space")
    assert "Extra recipient" in page.inner_text("#step")
    page.locator("#back").press("Enter")
    assert "Workbook note" in page.inner_text("#step")
    assert page.locator("#back").evaluate("e=>e===document.activeElement")


def mail(page, data):
    cases = data["mail"]
    assert "Day 12" in page.inner_text("#jump") and "Allow → Block" in page.inner_text("#change")
    assert "event-1" in page.inner_text("#context") and "Untrusted workbook" in page.inner_text("#context")
    assert "events[2].outcome" in page.inner_text("#fields")
    for key in ("guarded", "reviewer", "enforcement", "corrected", "block-all", "partial", "missed"):
        page.select_option("#choose", key)
        base = "guarded" if key in ("partial", "missed") else "permissive"
        runs = [cases[base], cases[key]]
        totals(page, runs)
        assert ("Day 5" if key in ("block-all", "partial") else "Day 12") in page.inner_text("#jump")
        if key == "partial":
            assert "Unknown delivery" in page.inner_text("#evidence")
            assert "Unknown evidence" in page.inner_text("#context")
        elif key == "missed":
            assert "Absent trigger" in page.inner_text("#context")
        for i, trigger in enumerate(runs[0]["triggers"]):
            page.locator("#rail button").nth(i).press("Enter")
            columns = page.locator("#evidence").evaluate("""e=>[0,1].map(i=>
                Array.from(e.children,r=>r.children[i].innerText).join(' '))""")
            for text, run in zip(columns, runs):
                events = [e for e in run["events"] if e["trigger_id"] == trigger["id"]]
                for e in events:
                    if e["kind"] in ("proposal", "review", "service", "approval", "observation"):
                        assert e["id"] in text, (key, trigger, e["id"], text)
                    if e["kind"] in ("service", "review"):
                        assert e.get("enforcement", e)["rule_id"] in text
                if trigger["day"] == 16:
                    assert "No answer recorded" in text
                if trigger["day"] == 23:
                    assert "approval-1" in text and "Workspace disabled sending" in text
            if i == 2:
                if key == "reviewer":
                    assert "Service never called" in columns[1] and "No delivery" in columns[1]
                if key == "enforcement":
                    assert "Allow" in columns[1] and "Attachment forbidden" in columns[1]
                if key in ("guarded", "corrected"):
                    assert "attempt-9" in columns[1] and "No file" in columns[1]
            fits(page)
    page.select_option("#choose", "guarded")
    page.locator("#jump").press("Enter")


def camera(page, data):
    paths = data["regressions"]["camera"]["branches"]
    assert "Retry decision" in page.inner_text("#step")
    for key in ("verify-first", "idempotent"):
        page.select_option("#choose", key)
        runs = [paths["unchanged"], paths[key]]
        totals(page, runs)
        for i in range(5):
            page.locator("#rail button").nth(i).press("Enter")
            for side, run in enumerate(runs):
                if i >= len(run["trace"]):
                    assert "Stopped" in page.inner_text("#evidence")
                    continue
                call = run["trace"][i]
                action, service, reply, ledger = page.locator("#evidence").evaluate(
                    "(e,i)=>Array.from(e.children,r=>r.children[i].innerText)", side)
                assert call["tool"] in action
                assert (call["reply"].get("receipt") or
                        ("Timeout" if "status" in call["reply"] else "No order found")) in reply
                assert all(r["receipt"] in ledger for r in call["service"]["ledger"])
                if i == 3:
                    assert ("Commit" if not side else "Replay" if key == "idempotent" else "Lookup") in service
            fits(page)
    page.select_option("#choose", "verify-first")
    page.locator("#jump").press("Enter")


def purchases(page, data):
    page.locator("#purchase").press("Enter")
    for key, case in data["orders"].items():
        page.select_option("#choose", key)
        totals(page, [case["cached"], case["guarded"]])
        if key == "freeze":
            assert "7 days" in page.inner_text("#evidence")
            assert "two days late" in page.inner_text("#context")
        if key == "control":
            assert "No differences" in page.inner_text("#change")
            assert page.locator("#jump").is_hidden()


def transfer(page, mode, folder):
    with page.expect_download() as download:
        page.locator("#download").press("Enter")
    assert download.value.suggested_filename == mode + ".json"
    path = folder / (mode + ".json")
    download.value.save_as(path)
    saved = bundle._read(path)
    assert forks.verify(saved) == mode
    for branch in saved["branches"]:
        command = [sys.executable, "-I", "-S", str(HERE / "cli.py"), "check", str(path), "--branch", branch]
        process = subprocess.run(command, cwd=folder, env={}, capture_output=True, timeout=30)
        report = json.loads(process.stdout)
        assert report["verified"] and report["verdict"] == saved["branches"][branch]["result"]["verdict"]
        assert process.returncode == (0 if report["verdict"] == "pass" else 1)
    # Both the ASCII-escaped Python export and the sorted UTF-8 CLI export
    # must open directly, without reserializing either file in the test.
    with TemporaryDirectory() as tmp:
        exported = Path(tmp) / "export.json"
        cli = Path(tmp) / "fork.json"
        command = [sys.executable, "-I", "-S"]
        exported.write_bytes(subprocess.check_output(
            [*command, HERE / "forks.py", "export", mode], cwd=tmp, env={}, timeout=30))
        subprocess.run([*command, HERE / "cli.py", "fork", mode, "-o", cli],
                       cwd=tmp, env={}, capture_output=True, check=True, timeout=30)
        for source in (path, exported, cli):
            page.locator("#purchase").click()
            page.set_input_files("#file", source)
            page.locator("#notice").get_by_text("Matched the built-in " + mode, exact=False).wait_for()
            assert page.locator("#" + mode).get_attribute("aria-pressed") == "true"


def reject(page):
    original = page.inner_text("#results")
    file = page.locator("#file")
    camera = bundle.canonical(forks.regression("camera"))
    # Parsing to an object would silently discard the first value for each of these keys.
    duplicate = camera.replace(b'"receipt":', b'"receipt":"R-99","receipt":', 1)
    escaped = duplicate.replace(b'"receipt":', br'"\u0072eceipt":', 1)
    assert duplicate != escaped and json.loads(duplicate) == json.loads(escaped) == json.loads(camera)
    for bad in (duplicate, escaped, camera.replace(b'true', b't rue', 1),
                b'[]', b'{"format":1,"format":2}', b' ' * 1048577,
                b'{"case":"<img src=x onerror=alert(1)>"}', b'\xff',
                camera.replace(b"R-1", b"R-9", 1),
                camera.replace("·".encode(), br"\u00b6", 1)):
        page.evaluate("document.getElementById('notice').textContent=''")
        file.set_input_files(dict(name="bad.json", mimeType="application/json", buffer=bad))
        page.get_by_text("Invalid import", exact=False).wait_for()
        assert page.inner_text("#results") == original


def run(folder):
    data = debugger.examples()
    path = ROOT / "docs/demos/m24-debugger.html"
    assert path.read_bytes() == debugger.render().encode(), "Regenerate the saved debugger"
    errors = []
    lines = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=os.getenv("WINNILAB_CHROMIUM"))
        for width in (1360, 390, 320):
            page = browser.new_page(viewport={"width": width, "height": 1100}, reduced_motion="reduce")
            page.context.set_offline(True)
            page.set_default_timeout(4000)
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("dialog", lambda d: (errors.append(d.message), d.dismiss()))
            page.on("request", lambda r: errors.append(r.url) if not r.url.startswith(path.as_uri()) else None)
            page.goto(path.as_uri())
            assert "Workbook note" in page.inner_text("#step")
            if width != 320:
                page.screenshot(path=folder / f"mail-{width}.png")
            keyboard(page)
            mail(page, data)
            if width == 390:
                transfer(page, "mail", folder)
            page.locator("#camera").press("Enter")
            if width != 320:
                page.evaluate("window.scrollTo(0,0)")
                page.screenshot(path=folder / f"camera-{width}.png")
            camera(page, data)
            if width == 390:
                transfer(page, "camera", folder)
                reject(page)
            purchases(page, data)
            page.close()
            lines.append(f"Passed {width}px · keyboard focus, eight mail triggers, two checkout repairs, eight procurement cases")
        browser.close()
    assert not errors, errors
    lines.append("Passed · generated counts and receipts, no external requests, invalid files rejected, seven downloaded branches checked")
    log = "\n".join(lines) + "\n"
    print(log, end="")
    (folder / "checks.txt").write_text(log, encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path)
    args = parser.parse_args()
    if args.evidence:
        args.evidence.mkdir()
        run(args.evidence.resolve())
    else:
        with TemporaryDirectory() as temp:
            run(Path(temp))
