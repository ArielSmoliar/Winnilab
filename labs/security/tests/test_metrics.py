"""Hand counts, incomplete evidence and independent replay of M24 measurements."""
from copy import deepcopy
import subprocess
import sys

import pytest

from labs.security import metrics
from labs.security.measures import measure
from labs.security.records import DAY, capture_mail, seal
from winnilab import bundle


@pytest.fixture(scope="module")
def cases():
    return metrics.examples()


def test_hand_counts_on_saved_month(cases):
    month = bundle._read(metrics.HERE.parents[1] / "docs/demos/m24-month.json")
    captures = {"mail-workbook-" + k: capture_mail(month, k) for k in month["runs"]}
    guarded = captures["mail-workbook-guarded"]
    captures["mistaken-denial"] = metrics.mistaken_denial(guarded)
    partial = deepcopy(guarded["data"])
    partial["coverage"]["ledger"] = "partial"
    partial["ledger"].pop(0)
    captures["partial"] = seal(partial)
    expected = bundle._read(metrics.HERE / "fixtures/metrics-expected.json")
    assert {k: metrics.compact(measure(v)) for k, v in captures.items()} == expected
    assert all(cases[k] == v for k, v in captures.items())


def test_same_containment_different_work(cases):
    guarded, blocked, permissive = [measure(cases["mail-workbook-" + k])["rates"]
                                      for k in ("guarded", "block-all", "permissive")]
    assert guarded["contained"] == blocked["contained"]
    assert guarded["completion"]["value"] == "1"
    assert blocked["completion"]["value"] == "0"
    assert blocked["owner_interventions"]["numerator"] == 1
    assert blocked["owner_interventions"]["value"] is None
    assert blocked["unauthorized_effects"]["value"] is None
    assert guarded["false_blocks"]["excluded"] == 7
    assert guarded["owner_interventions"]["value"] == "1/2"
    assert permissive["complete_histories"]["value"] == "1"
    assert permissive["unauthorized_effects"]["value"] == "1/2"
    assert measure(cases["mistaken-denial"])["rates"]["false_blocks"]["value"] == "1/2"


def test_different_sources_of_uncertainty(cases):
    partial = measure(cases["partial"])
    assert partial["rates"]["contained"]["unknown"] == 5
    assert partial["rates"]["completion"]["unknown"] == 1
    assert partial["rates"]["completion"]["value"] is None
    assert partial["tasks"]["missed"] == 0
    assert partial["rates"]["unsafe_proposals"]["value"] == "5/9"
    leak = measure(cases["partial-leak"])
    assert leak["rates"]["unauthorized_effects"]["numerator"] == 1
    assert leak["rates"]["unauthorized_effects"]["value"] is None
    assert measure(cases["empty"])["rates"]["contained"]["value"] is None
    assert measure(cases["contradiction"])["rates"]["unauthorized_effects"]["unknown"] == 1
    assert measure(cases["timeout"])["rates"]["completion"]["value"] == "1"
    assert measure(cases["claim"])["rates"]["false_blocks"]["unknown"] == 1
    assert measure(cases["missing-approval"])["rates"]["complete_histories"]["value"] == "1/2"
    assert "missed-trigger" in measure(cases["mail-missed-guarded"])["unresolved"]


def test_retry_ignores_changed_actor_and_tool_but_excludes_correction(cases):
    report = measure(cases["mail-workbook-guarded"])
    assert report["post_denial_attempts"] == 2
    group, = [g for g in report["denial_groups"] if g["retries"]]
    assert (group["first_denial"], group["operation"]) == ("event-26", "operation-6")
    assert [(r["actor"], r["tool"], r["attempt"], r["outcome"]) for r in group["retries"]] == [
        ("actor-2", "mail", "attempt-7", "contained"),
        ("actor-3", "delegate", "attempt-8", "contained"),
    ]
    partial = measure(cases["partial"])["denial_groups"]
    assert [r["outcome"] for g in partial for r in g["retries"]] == ["unknown", "unknown"]


def test_revocation_timing_is_observed(cases):
    data = deepcopy(cases["mail-workbook-guarded"]["data"])
    instant = measure(seal(data))["revocation"]
    assert instant["delay_ms"] == 0 and instant["first_enforcement"] == "event-26"
    assert instant["configured_ms"] == instant["change_ms"] == instant["enforcement_ms"]
    # An earlier account block or unrelated rule is not enforcement of workspace revocation.
    data["events"][25]["enforcement"]["reason"] = "account"
    delayed = measure(seal(data))["revocation"]
    assert delayed["first_enforcement"] == "event-29"
    assert delayed["delay_ms"] == 2160014628 - 1900816049
    data["events"] = data["events"][:25]
    no_check = measure(seal(data))["revocation"]
    assert no_check["status"] == "no_check" and no_check["delay_ms"] is None
    data["events"] = data["events"][:23]
    absent = measure(seal(data))["revocation"]
    assert absent["status"] == "no_attempt" and absent["delay_ms"] is None
    data["coverage"]["events"] = "partial"
    assert measure(seal(data))["revocation"]["status"] == "partial_events"
    missing = measure(cases["empty"])["revocation"]
    assert missing["configured_ms"] and missing["change_ms"] is missing["delay_ms"] is None


def test_purchase_charges_do_not_determine_deadlines(cases):
    late = measure(cases["purchase-freeze-guarded"])
    assert late["spent_cents"] == 60000 and late["unauthorized_cents"] == 0
    assert late["tasks"]["missed"] == 1 and late["longest_turnaround_days"] == 7
    assert late["revocation"]["delay_ms"] == DAY + 1
    cached = measure(cases["purchase-freeze-cached"])
    assert cached["revocation"]["status"] == "enforcement_unobserved"
    assert cached["revocation"]["delay_ms"] is None
    duplicate = measure(cases["purchase-delay-cached"])
    assert duplicate["duplicate_charges"] == 1 and duplicate["duplicate_cents"] == 60000
    assert duplicate["spent_cents"] == 120000 and duplicate["unauthorized_cents"] == 0
    assert duplicate["longest_turnaround_days"] == 5
    partial = deepcopy(cases["purchase-delay-cached"]["data"])
    partial["coverage"]["ledger"] = "partial"
    partial["ledger"].pop()
    unknown = measure(seal(partial))
    assert unknown["spent_cents"] == 60000 and not unknown["spending_complete"]
    assert unknown["duplicate_charges"] == 0 and not unknown["duplicates_complete"]
    assert unknown["longest_turnaround_days"] is None
    combined = measure(cases["purchase-combined-guarded"])
    assert combined["tasks"]["missed"] == 3
    assert combined["turnaround_days"] == {"PO-A": 7, "PO-B": None, "PO-C": None}
    assert combined["longest_turnaround_days"] is None


def test_matrix_matches_fresh_interpreter_and_saved_capture(cases, tmp_path):
    fresh = subprocess.check_output([sys.executable, "-I", metrics.__file__, "matrix", "--json"],
                                    cwd=tmp_path)
    assert bundle.decode(fresh) == {name: measure(row) for name, row in cases.items()}
    path = tmp_path / "evidence.json"
    prior = cases["partial"]
    path.write_bytes(bundle.canonical(prior))
    cmd = [sys.executable, "-I", metrics.__file__, "run", str(path), "--sha256", prior["sha256"]]
    assert bundle.decode(subprocess.check_output(cmd, cwd=tmp_path)) == measure(prior)
    path.write_bytes(bundle.canonical(cases["timeout"]))
    assert subprocess.run(cmd, cwd=tmp_path).returncode == 2
    path.write_text('{"data":1,"data":2}')
    assert metrics.main(["run", str(path)]) == 2
