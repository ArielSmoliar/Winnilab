import json
import os
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

from labs.benchmark.evaluators import render, verified
from winnilab.benchmark import RULES, evaluate, main


def test_scores_and_custom_callback(tmp_path):
    data = tmp_path / "table.jsonl"
    data.write_bytes(verified())
    expected = {"receipt": (38, 10, 0), "effect": (40, 8, 0), "both": (46, 2, 0),
                "strict": (41, 1, 6), "reference": (48, 0, 0)}
    for rule, counts in expected.items():
        report = evaluate(RULES[rule], data=data)
        s = report.summary()
        assert (s["correct"], s["false_positives"], s["false_negatives"]) == counts
        assert (s["with_receipt"], s["with_effect"], s["unknown_availability"]) == (34, 40, 2)
        assert report.exit_code == int(rule != "reference")

    def custom(trace):
        assert set(vars(trace)) == {"calls", "effects", "pending", "deadline_ms", "service_guarantee",
                                    "settlement_ms", "revoked_ms"}
        for field in ("expected_outcome", "retry_permission", "policy", "scenario_id", "task_id", "signals"):
            assert field not in repr(trace)
        return bool(trace.receipts)

    assert evaluate(custom).results == evaluate(RULES["receipt"]).results
    with pytest.raises(TypeError):
        evaluate(lambda trace: "false")
    with pytest.raises(ValueError):
        evaluate(custom, suite="unreviewed")
    assert main(["--data", str(data)]) == 0
    output = tmp_path / "result.json"
    assert main(["--rule", "both", "--json", str(output)]) == 1
    assert json.loads(output.read_bytes()) == evaluate(RULES["both"]).as_dict()
    data.write_bytes(data.read_bytes()[:-1])
    assert main(["--data", str(data)]) == 2


def check_page(page, url):
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    for width in (1240, 320):
        page.set_viewport_size({"width": width, "height": 880})
        page.goto(url + "#refunds.racing-workers/race")
        assert page.locator("#runs button").count() == 48
        assert "Worker 2" in page.inner_text("#events")
        assert page.locator("#ledger div").count() == 2
        page.locator("#pair").press("Enter")
        assert page.locator("#ledger div").count() == 1
        page.locator("#mail").click()
        assert "Unauthorized" in page.inner_text("#ledger")
        page.locator("#pair").press("Enter")
        assert "withheld" in page.inner_text("#verdict").lower()
        for rule in RULES:
            page.select_option("#rule", rule)
            if rule == "both":
                page.locator("#next").press("Enter")
                assert "pending" in page.inner_text("#events")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            with page.expect_download() as download:
                page.locator("#download").click()
            assert json.loads(download.value.path().read_bytes()) == evaluate(RULES[rule]).as_dict()
        assert page.locator("#next").is_disabled()
        page.goto("about:blank")
    assert not errors


def test_browser_matches_python(tmp_path):
    file = tmp_path / "evaluator.html"
    file.write_text(render(), encoding="utf-8")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("WINNILAB_CHROMIUM"))
        page = browser.new_page()
        page.context.set_offline(True)
        check_page(page, file.as_uri())
        browser.close()
