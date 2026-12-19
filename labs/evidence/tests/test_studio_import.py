"""The Studio importer reconciles by identity and exports only minimized facts."""
from copy import deepcopy
import json
from pathlib import Path

import pytest

from evidence_lab.incident import read, reconstruct
from evidence_lab.incident_cli import main
from evidence_lab.studio import AUTHORITY, FORMAT, import_incident

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def pair(profile):
    return [read(EXAMPLES / profile / f"{name}.json") for name in ("trace", "ledger")]


@pytest.fixture
def records():
    return pair("studio")


def test_legacy_profile_uses_original_reconstruction(capsys):
    trace, ledger = pair("incident")
    for evidence in (ledger, None, dict(ledger, complete=False), dict(ledger, operation_id="other")):
        old = reconstruct(trace, evidence)
        report = import_incident(trace, evidence, m13=True)
        assert report["format"] == FORMAT and report["profile"] == "m13"
        op, = report["operations"]
        for key in ("attempts", "verdict", "issues", "completeness"):
            assert op[key] == old[key]
        assert op["coverage"] is None and op["unit"] == "cents" and op["value"] == 4800
    paths = [str(EXAMPLES / "incident" / f"{name}.json") for name in ("trace", "ledger")]
    assert main(["import", "--m13", *paths]) == 0
    op, = json.loads(capsys.readouterr().out)["operations"]
    assert op["verdict"] == "duplicate"
    assert [(c["attempt"], c["at_ms"], c["value"]) for c in op["commits"]] == [
        (2, 110, 4800), (1, 560, 4800)]
    assert main(["import", *paths]) == 2  # No implicit fallback to another profile.


def test_aliases_and_verdict_survive_reordering(records):
    trace, ledger = records
    original = deepcopy(records)
    report = import_incident(trace, ledger)
    assert records == original
    assert report == read(EXAMPLES / "studio" / "report.json")
    first, second = report["operations"]
    assert first["verdict"] == "duplicate" and second["verdict"] == "single"
    assert [(c["attempt"], c["at_ms"]) for c in first["commits"]] == [(3, 110), (1, 560)]
    assert second["commits"][0]["attempt"] == 1
    a, _, c = first["attempts"]
    assert c["receipt"] == first["commits"][0]["receipt"]
    assert a["instruction_id"] == c["instruction_id"] != second["attempts"][0]["instruction_id"]
    assert c["policy_id"] == second["attempts"][0]["policy_id"]
    assert set(AUTHORITY) <= c.keys()
    trace["operations"][0]["attempts"].reverse()
    ledger["operations"][1]["commits"].reverse()
    for data in records:
        data["operations"].reverse()
    assert import_incident(trace, ledger) == report


def test_simultaneous_equal_commits_cannot_substitute_for_one_another(records):
    trace, ledger = records
    late, success = ledger["operations"][1]["commits"]
    late["at_ms"] = success["at_ms"]
    expected = import_incident(trace, ledger)
    assert expected["operations"][0]["verdict"] == "duplicate"
    ledger["operations"][1]["commits"].reverse()
    assert import_incident(trace, ledger) == expected
    late["attempt_id"], success["attempt_id"] = success["attempt_id"], late["attempt_id"]
    assert import_incident(trace, ledger)["operations"][0]["verdict"] == "inconclusive"


@pytest.mark.parametrize("edit", [
    "missing_operation", "missing_coverage", "partial", "short", "wrong_operation",
    "wrong_attempt", "missing_attempt", "missing_receipt", "reused_receipt", "reused_attempt",
    "mismatch", "wrong_unit", "empty", "no_success", "before_attempt", "after_success",
    "wrong_receipt", "receipt_on_timeout", "no_reply_receipt", "outside_window",
])
def test_only_the_disputed_claim_becomes_inconclusive(records, edit):
    trace, ledger = records
    attempts = trace["operations"][0]["attempts"]
    row = ledger["operations"][1]
    late, success = row["commits"]
    if edit == "missing_operation":
        ledger["operations"].pop()
    elif edit == "missing_coverage":
        del row["coverage"]
    elif edit == "partial":
        del row["complete"]
    elif edit == "short":
        row["coverage"]["end_ms"] = 110
    elif edit == "wrong_operation":
        row["operation_id"] = "elsewhere"
    elif edit == "wrong_attempt":
        late["attempt_id"] = "other"
    elif edit == "missing_attempt":
        del late["attempt_id"]
    elif edit == "missing_receipt":
        del late["receipt"]
    elif edit == "reused_receipt":
        late["receipt"] = success["receipt"]
    elif edit == "reused_attempt":
        late.update(attempt_id="c", at_ms=110)
    elif edit == "mismatch":
        late["value"] += 1
    elif edit == "wrong_unit":
        late["unit"] = "cents"
    elif edit == "empty":
        row["commits"].clear()
    elif edit == "no_success":
        row["commits"].pop()
    elif edit == "before_attempt":
        success["at_ms"] = 99
    elif edit == "after_success":
        success["at_ms"] = 111
    elif edit == "wrong_receipt":
        success["receipt"] = "booking-62"  # Matches the other operation at the same time.
    elif edit == "receipt_on_timeout":
        attempts[0]["receipt"] = late["receipt"]
    elif edit == "no_reply_receipt":
        del attempts[-1]["receipt"]
    elif edit == "outside_window":
        late["at_ms"] = 601
    first, second = import_incident(trace, ledger)["operations"]
    assert first["verdict"] == "inconclusive" and first["issues"]
    assert second["verdict"] == "single" and not second["issues"]
    if edit in ("missing_attempt", "wrong_attempt"):
        assert first["commits"][1]["attempt"] is None


def test_no_implicit_join_across_applications(records):
    trace, ledger = records
    missing = import_incident(trace)
    assert all(op["verdict"] == "inconclusive" and op["completeness"] == "missing"
               and not op["commits"] for op in missing["operations"])
    assert import_incident(trace, dict(ledger, application_id="different")) == missing


@pytest.mark.parametrize("obj,field,bad", [
    (0, "format", "winnilab-studio-trace/2"), (1, "format", "other"),
    (0, "application_id", ""), (1, "application_id", 1),
    (0, "operations", []), (1, "operations", [1]), (2, "attempts", []),
    (2, "window", {"start_ms": 10, "end_ms": 9}), (2, "unit", "other"),
    (2, "value", True), (2, "value", 1.1), (2, "value", 1_000_001),
    (3, "outcome", "unknown"), (3, "attempt_id", None), (3, "approval_id", " " * 3),
    (3, "start_ms", -1), (3, "end_ms", 0), (4, "complete", "yes"),
    (4, "commits", None), (5, "receipt", ["bad"]), (5, "at_ms", False),
    (5, "value", 0), (5, "unexpected", "extra"), (5, "metadata", "invalid"),
])
def test_invalid_inputs_are_rejected(records, obj, field, bad):
    trace, ledger = records
    op, service = trace["operations"][0], ledger["operations"][1]
    objects = [trace, ledger, op, op["attempts"][0], service, service["commits"][0]]
    objects[obj][field] = bad
    with pytest.raises(ValueError):
        import_incident(trace, ledger)


@pytest.mark.parametrize("collection", ["trace", "ledger", "attempts", "many_commits"])
def test_ambiguous_keys_and_oversized_ledger_are_rejected(records, collection):
    trace, ledger = records
    if collection == "many_commits":
        ledger["operations"][0]["commits"] *= 33
    else:
        rows = {"trace": trace["operations"], "ledger": ledger["operations"],
                "attempts": trace["operations"][0]["attempts"]}[collection]
        rows.append(rows[0])
    with pytest.raises(ValueError):
        import_incident(trace, ledger)


def test_allowlist_covers_exports_cli_errors_and_logs(records, tmp_path, capsys, caplog):
    trace, ledger = records
    expected = import_incident(trace, ledger)
    sensitive = dict(secret="sk-synthetic-824", person="person@example.invalid",
                     prompt="Do the private thing", headers={"Authorization": "Bearer synthetic-687"},
                     url="https://private.invalid/project?token=123")
    # Even values inside supported ID slots must be replaced, at every level.
    for row in (trace, ledger):
        row.update(application_id=sensitive["url"], metadata=sensitive)
    op, service = trace["operations"][0], ledger["operations"][1]
    for row in (op, service):
        row.update(operation_id="a-" + sensitive["person"], metadata=sensitive)
    op["window"]["metadata"] = service["coverage"]["metadata"] = sensitive
    success, post = op["attempts"][-1], service["commits"][-1]
    for row in (success, post):
        row.update(attempt_id=sensitive["prompt"], receipt=sensitive["secret"], metadata=sensitive)
    success["approval_id"] = sensitive["headers"]["Authorization"]
    assert import_incident(trace, ledger) == expected

    paths = [tmp_path / (sensitive["secret"] + suffix) for suffix in ("-trace", "-service")]
    for path, obj in zip(paths, records):
        path.write_text(json.dumps(obj))
    args = ["import", *map(str, paths)]
    dest = tmp_path / sensitive["person"]
    assert main(args) == 0
    assert main([*args, "-o", str(dest)]) == 0
    assert read(dest) == expected
    assert main([*args, "-o", str(dest)]) == 2
    success["outcome"] = sensitive["prompt"]
    with pytest.raises(ValueError) as error:
        import_incident(trace, ledger)
    paths[0].write_text(json.dumps(trace))
    assert main(args) == 2
    paths[0].write_text(sensitive["url"])
    assert main(args) == 2
    assert main(["import", str(tmp_path / sensitive["secret"])]) == 2
    out, err = capsys.readouterr()
    assert json.loads(out) == expected and err
    text = out + err + str(error.value) + dest.read_text() + caplog.text
    for private in ("sk-synthetic", "person@", "private thing", "Authorization", "synthetic-687",
                    "private.invalid", "metadata", "revision-2", "booking-62", "rule-8"):
        assert private not in text


@pytest.mark.parametrize("extra", [
    ["--private-token=canary"], ["private-canary.json"], ["--m13=canary"],
    ["-o", "private-canary.json", "--secret-canary"],
])
def test_cli_usage_errors_never_echo_arguments(extra, capsys, caplog):
    with pytest.raises(SystemExit) as result:
        main(["import", "canary-trace", "canary-ledger", *extra])
    assert result.value.code == 2
    out, err = capsys.readouterr()
    assert err and "canary" not in out + err + caplog.text


@pytest.mark.parametrize("field", AUTHORITY)
@pytest.mark.parametrize("invalid", [True, 9, {}, [], None, "", "a" * 257])
def test_optional_authority_ids_are_checked_when_present(records, field, invalid):
    trace, ledger = records
    trace["operations"][0]["attempts"][0][field] = invalid
    with pytest.raises(ValueError):
        import_incident(trace, ledger)
