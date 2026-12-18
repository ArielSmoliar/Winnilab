"""Exercise local execution and recheck the actual browser download in a fresh process."""
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright


ROOT = Path(__file__).resolve().parent
CLI = "winnilab-reliability"
CONFIGS = ["connect.json", "candidate.json"]


def exercise(folder):
    with subprocess.Popen([CLI, "serve", *CONFIGS], cwd=ROOT, stdout=subprocess.PIPE,
                          text=True) as server:
        try:
            line = server.stdout.readline()
            assert line.startswith("Open http://127.0.0.1:"), line
            errors = []
            with sync_playwright() as pw:
                browser = pw.chromium.launch(executable_path=os.getenv("WINNILAB_CHROMIUM"))
                page = browser.new_page()
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.set_default_timeout(100_000)
                page.goto(line.split()[1])
                assert page.is_visible("#run") and page.is_disabled("#export")
                page.select_option("#fault", "delayed_reply")
                page.select_option("#checkpoint", "2")
                page.click("#run")
                page.wait_for_selector("#ledger >> text=R-2")
                page.click("#fork")
                page.wait_for_selector("#comparison")
                with page.expect_download() as download:
                    page.click("#export")
                output = folder / "regression.json"
                download.value.save_as(output)
                report = json.loads(output.read_bytes())
                assert report["after"] == 2
                assert report["baseline"]["fault"]["delay_ms"] == 150
                assert report["baseline"]["verdict"] == "fail"
                assert report["candidate"]["verdict"] == "pass"
                assert not errors, errors
                browser.close()
        finally:
            server.terminate()
    subprocess.run([CLI, "check", *CONFIGS, "--against", output], cwd=ROOT, check=True)
    subprocess.run([CLI, "inspect", output, "--html", folder / "review.html"], cwd=folder, check=True)


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        exercise(Path(tmp))
