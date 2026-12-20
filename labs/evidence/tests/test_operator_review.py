"""Only synthetic local files. No production jobs or real attestations."""
import json
from pathlib import Path

import pytest

from evidence_lab import feedback, operator_review as audit, studio_replay
from evidence_lab.incident import read
from winnilab.bundle import canonical

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def prepare(root, profile="studio", *, alternate=False):
    provider = profile if profile in ("langsmith", "langfuse") else None
    folder = EXAMPLES / ("studio" if provider else profile)
    options = dict(provider=provider, m13=profile == "incident")
    trace = read(EXAMPLES / "providers" / (provider + ".json") if provider else folder / "trace.json")
    ledger = read(folder / "ledger.json")
    if alternate:
        ledger["operations"][1]["commits"][0]["at_ms"] = 575
    replay = studio_replay.regression(trace, ledger, **options)
    for name, obj in (("regression", replay), ("trace", trace), ("ledger", ledger)):
        (root / f"{name}.json").write_bytes(canonical(obj))
    for name in ("baseline", "repair", "later"):
        feedback.export(root / name, root / "regression.json", root / "trace.json",
                        root / "ledger.json", branch="repair" if name == "later" else name, **options)
    record = dict(format="winnilab-operator-review/1", kind="rehearsal",
                  terms=dict(scope=True, reviewers=True, minimization=True, retention=True),
                  operator=dict(dispute="timeout-1", checkpoint="timeout-1",
                                effects=replay["baseline"]["ledger"]),
                  jobs=[dict(job=f"job-{i}", revision=str(i)*40,
                             regression_sha256=audit.fingerprint(replay)) for i in (1, 2)],
                  effort=dict(setup_seconds=80, diagnosis_seconds=35, verification_seconds=90,
                              help_seconds=7, adapter_lines=2, production_lines=0),
                  limits=["timing"])
    save(root, record)
    return options, record


def save(root, record):
    (root / "review.local.json").write_bytes(canonical(record))


@pytest.mark.parametrize("profile", ["studio", "incident", "langsmith", "langfuse"])
def test_rehearsals_cannot_be_approved_or_relabeled(tmp_path, profile):
    options, record = prepare(tmp_path, profile)
    result = audit.review(tmp_path, **options)
    assert result["status"] == "private preview" and result["summary"]["total_seconds"] == 205
    assert all(key not in json.dumps(result) for key in ("timeout-1", "job-2", "R-1", "booking-"))
    with pytest.raises(ValueError):
        audit.review(tmp_path, {}, **options)
    record["kind"] = "external"
    save(tmp_path, record)
    with pytest.raises(ValueError):
        audit.review(tmp_path, **options)


@pytest.mark.parametrize("change", ["revision", "job", "regression_sha256", "receipt",
                                    "order", "consent", "help", "extra", "dispute", "missing"])
def test_reject_inconsistent_or_missing_private_records(tmp_path, capsys, change):
    _, record = prepare(tmp_path)
    if change in ("revision", "job"):
        record["jobs"][1][change] = record["jobs"][0][change]
    elif change == "regression_sha256":
        record["jobs"][1][change] = "0"*64
    elif change == "receipt":
        record["operator"]["effects"][0]["receipt"] = "private-canary"
    elif change == "order":
        record["operator"]["effects"].reverse()
    elif change == "consent":
        record["terms"]["retention"] = False
    elif change == "help":
        record["effort"]["help_seconds"] = 9999
    elif change == "extra":
        record["private-canary"] = "do not log"
    elif change == "dispute":
        record["operator"]["dispute"] = "send-2"
    else:
        (tmp_path / "later" / "result.json").unlink()
    save(tmp_path, record)
    assert audit.main([str(tmp_path)]) == 2
    output = capsys.readouterr()
    assert not output.out and "private-canary" not in output.err and str(tmp_path) not in output.err


def test_linked_or_changed_ci_artifact_cannot_supply_a_second_run(tmp_path):
    prepare(tmp_path)
    later = tmp_path / "later" / "result.json"
    later.write_bytes((tmp_path / "baseline" / "result.json").read_bytes())
    with pytest.raises(ValueError):
        audit.review(tmp_path)
    later.unlink()
    later.hardlink_to(tmp_path / "repair" / "result.json")
    with pytest.raises(ValueError):
        audit.review(tmp_path)


def test_approval_binds_the_exact_aggregate_and_private_review(tmp_path):
    _, record = prepare(tmp_path, alternate=True)
    # Exercise the attestation path with invented data. A program cannot authenticate the operator.
    record["kind"] = "external"
    save(tmp_path, record)
    preview = audit.review(tmp_path)
    approval = dict(review_digest=preview["review_digest"], operator_confirmed=True,
                    later_ci_inspected=True, limitations_reviewed=True, approved_exact_summary=True)
    result = audit.review(tmp_path, approval)
    assert result["summary"] == preview["summary"] and "review_digest" not in result
    with pytest.raises(ValueError):
        audit.review(tmp_path, approval | {"later_ci_inspected": False})
    record["limits"].append("scope")
    save(tmp_path, record)
    with pytest.raises(ValueError):
        audit.review(tmp_path, approval)
