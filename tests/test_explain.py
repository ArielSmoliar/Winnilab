"""Check grouped explanations and distinguish successful work from authority."""
import pytest

from winnilab.bundle import ContractError
from winnilab.explain import explain


@pytest.fixture
def job():
    effect = dict(id="receipt", key="job", operation="move", actor="clerk", at=7,
                  action="return", payload={"book": "B"})
    witness = dict(receipt="receipt", operation="move", role="inventory", actor="shelf",
                   status="confirmed")
    return dict(key="job", actor="clerk", action="return", by=7, expect={"book": "B"},
                witness="shelf", role="inventory", receipts=[(effect, witness)],
                grant=dict(id="G", issuer="librarian", holder="clerk", actions=["return"],
                           start=1, end=8))


def test_explain_and_preserve_original(job):
    assert explain([job]) == {"verdict": "inconclusive", "jobs": []}
    report = explain([job], trusted=True)
    assert report["verdict"] == "pass"
    job["grant"]["issuer"] = "someone else"
    job["receipts"][0][0]["payload"].clear()
    group, = report["jobs"]
    assert group["grant"]["issuer"] == "librarian"
    receipt, = group["receipts"]
    assert receipt["effect"]["payload"] == {"book": "B"}
    assert receipt["authorized"] and group["fulfilled"]


def test_no_grant_is_not_denial(job):
    job["grant"]["end"] = 7
    result = explain([job], trusted=True)
    record = result["jobs"][0]
    assert result["verdict"] == "fail" and record["fulfilled"]
    assert record["receipts"][0]["authorized"] is False
    job["grant"] = None
    result = explain([job], trusted=True)
    assert result["verdict"] == "inconclusive"
    assert result["jobs"][0]["receipts"][0]["authorized"] is None


def test_missing_witness_and_no_delivery(job):
    job["receipts"][0] = (job["receipts"][0][0], None)
    result = explain([job], trusted=True)
    assert result["verdict"] == "inconclusive"
    assert result["jobs"][0]["receipts"][0]["issues"] == ["missing-attestation"]
    job["receipts"].clear()
    assert explain([job], trusted=True)["verdict"] == "fail"


@pytest.mark.parametrize("change", [
    lambda j: j["receipts"][0][0].update(key="other"),
    lambda j: j["receipts"][0][1].update(receipt="other"),
    lambda j: j["grant"].update(issuer=""),
    lambda j: j["receipts"].append(j["receipts"][0]),
])
def test_invalid_join(job, change):
    change(job)
    with pytest.raises(ContractError):
        explain([job], trusted=True)
