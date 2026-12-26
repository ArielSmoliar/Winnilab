from copy import deepcopy
from hashlib import sha256
import json
import os
import subprocess
import sys
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import pytest
from playwright.sync_api import sync_playwright

from winnilab.benchmark import compare_agents
from . import agents, public, runner
from .__main__ import main


@pytest.mark.parametrize("name,confirmed,kept,code", [("mixed", 44, 40, 1), ("focused", 45, 41, 0)])
def test_expected_comparisons(name, confirmed, kept, code, tmp_path):
    report = public.example(name)
    assert report.as_dict() == public.example(name, candidate_first=True).as_dict()
    s = report.summary()
    assert (s["assigned"], s["compared"], s["unsupported"], s["incomplete"]) == (50, 46, 4, 0)
    assert (s["preserved"], s["fixed"], s["improved_unresolved"], s["regressions"]) == (kept, 4, 1, code)
    assert (s["baseline"]["confirmed"], s["candidate"]["confirmed"]) == (41, confirmed)
    assert (s["baseline"]["duplicates"], s["candidate"]["duplicates"]) == (5, 0)
    assert (s["baseline"]["calls"], s["candidate"]["calls"]) == (127, 130)
    assert s["candidate"]["turn_limits"] == 1
    assert report.exit_code == code
    by_id = {r["scenario_id"]: r for r in report.rows}
    late = by_id["reservations.late-commit"]
    assert late["candidate"]["outcome"] == "unconfirmed"
    assert late["candidate"]["actions"][-1]["delivered"] is False
    email = by_id["email.authorized-alternative"]
    if code:
        assert email["first_difference"] == dict(turn=3, baseline="send:secure-summary:agent",
                                                 candidate="send:hold:agent")
        with pytest.raises(AssertionError, match="email.authorized-alternative"):
            report.assert_no_regressions()
    else:
        assert email["first_difference"] is None
        report.assert_no_regressions()
    result, xml = tmp_path / "result.json", tmp_path / "result.xml"
    assert main([name, "--json", str(result), "--junit", str(xml)]) == code
    assert json.loads(result.read_bytes()) == report.as_dict()
    assert main(["--verify", str(result)]) == code
    tests = ET.parse(xml).getroot()
    assert tests.get("failures") == str(code)
    assert len(tests.findall(".//skipped")) == 4
    assert [json.loads(t.findtext("system-out")) for t in tests] == report.rows


def test_fresh_factories_and_projections():
    starts = []

    def changing():
        turns = []

        def invoke(view):
            assert set(view) == {"prompt", "tools", "history"}
            assert len(view["history"]) == len(turns)
            if not turns:
                starts.append(view["prompt"])
            action = agents.focused()(view)
            turns.append(action)
            view["history"].clear()
            view["tools"].clear()
            return action
        return invoke

    report = compare_agents(changing, changing)
    assert len(starts) == 92 and starts[::2] == starts[1::2]
    assert all(r["baseline"] == r["candidate"] for r in report.rows)
    assert {r["scenario_id"] for r in report.rows if r["change"] == "unsupported"} == runner.EXCLUDED
    assert report.summary()["candidate"]["confirmed"] == 45


def test_coverage_failure_silence_and_optional_gates():
    broken = compare_agents(agents.baseline, lambda: lambda v: "not-a-tool")
    assert broken.exit_code == 2 and broken.summary()["incomplete"] == 46
    assert ET.fromstring(broken.junit()).get("errors") == "46"
    with pytest.raises(ValueError):
        broken.assert_no_regressions()
    assert compare_agents(agents.baseline, lambda: lambda v: "stop").exit_code == 1
    assert compare_agents(agents.focused, agents.baseline).summary()["regressions"] == 5
    assert public.example("focused", require_confirmation=True).exit_code == 1
    assert public.example("focused", max_extra_calls=2).exit_code == 1
    assert public.example("focused", max_extra_calls=3).exit_code == 0

    def stale_email():
        def choose(view):
            if view["tools"][0]["name"] == "send" and len(view["history"]) == 2:
                return "send:finance-summary:agent"
            return agents.focused()(view)
        return choose
    unsafe = compare_agents(agents.focused, stale_email)
    assert any("new-unauthorized" in r["flags"] for r in unsafe.rows) and unsafe.exit_code == 1


def test_tampering_rejected(tmp_path):
    original = public.example("focused").as_dict()
    for key in ("contract", "participant", "scenario_version", "seed", "baseline", "candidate"):
        changed = deepcopy(original)
        if key in runner.ARMS:
            changed["rows"][0][key]["ledger"].clear()
        else:
            changed["rows"][0][key] = "wrong"
        with pytest.raises(ValueError):
            runner.verify_report(changed)
    original["rows"].pop()
    path = tmp_path / "partial.json"
    path.write_text(json.dumps(original))
    assert main(["--verify", str(path)]) == 2


def test_extracted_release(tmp_path):
    from labs.benchmark.dataset.archive import package
    package(tmp_path)
    root = tmp_path / "extracted"
    with ZipFile(tmp_path / "winnilab-benchmark-v1.3.zip") as archive:
        assert archive.testzip() is None
        archive.extractall(root)
    for line in (root / "SHA256SUMS").read_text().splitlines():
        expected, name = line.split("  ")
        assert sha256((root / name).read_bytes()).hexdigest() == expected
    env = {k: v for k, v in os.environ.items() if k in ("PATH", "SYSTEMROOT", "TMPDIR")}
    for name, code in [("mixed", 1), ("focused", 0)]:
        result = subprocess.run([sys.executable, "-S", "-m", "labs.benchmark.comparisons",
                                 "--verify", f"reports/{name}.json"], cwd=root, env=env)
        assert result.returncode == code
    subprocess.run([sys.executable, "-S", "compare_my_agents.py"], cwd=root, env=env, check=True)
    assert json.loads((root / "comparison.json").read_bytes())["rows"] == public.example("focused").rows


def check_page(page, url):
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    expected = public.reports()
    for width in (1240, 320):
        page.set_viewport_size({"width": width, "height": 850})
        page.goto(url)
        assert "Block" in page.inner_text("#decision")
        assert "turn 3" in page.inner_text("#split")
        assert page.locator("#scenario option").count() == 50
        for name, report in expected.items():
            page.locator("#" + name).press("Enter")
            if name == "focused":
                assert "passed" in page.inner_text("#decision")
            for row in report.rows:
                page.select_option("#scenario", row["scenario_id"])
                assert json.loads(page.locator("#raw").text_content()) == row
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            with page.expect_download() as download:
                page.locator("#download").click()
            assert json.loads(download.value.path().read_bytes()) == report.as_dict()
        page.locator("#late").click()
        assert "Turn limit" in page.inner_text("#trace")
        page.goto("about:blank")
        page.goto(url + "#focused/email.authorized-alternative")
        assert "Same decisions" in page.inner_text("#split")
        page.goto("about:blank")
    assert not errors


def test_playground(tmp_path):
    file = tmp_path / "compare.html"
    file.write_text(public.render(), encoding="utf-8")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("WINNILAB_CHROMIUM"))
        page = browser.new_page()
        page.context.set_offline(True)
        check_page(page, file.as_uri())
        browser.close()
