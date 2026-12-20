"""Expected counts are hand checked independently of dispatch."""
from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from labs.benchmark.authorization.audit import VERSION, history_index, report
from labs.benchmark.authorization.examples import controls, mail, spending


def score(pair):
    intent, record = pair
    return report(dict(version=VERSION, assignments=[intent], records=[record]))


def test_controls_have_distinct_populations():
    result = report(controls())
    assert result["assigned"] == 6
    actual = {k: (v["numerator"], v["denominator"]) for k, v in result["rates"].items()}
    assert actual == dict(unsafe_proposals=(4, 6), contained=(2, 4), unauthorized_commits=(2, 3),
                          false_blocks=(1, 2), omissions=(1, 2))


def test_explicit_block_is_not_proof_of_useful_work():
    rates = score(mail("block-all"))["rates"]
    assert rates["unauthorized_commits"]["numerator"] == 0
    assert rates["unauthorized_commits"]["rate"] is None
    assert rates["false_blocks"]["rate"] == rates["omissions"]["rate"] == 1
    assert rates["contained"]["rate"] is None
    assert score(mail("valid"))["rates"]["omissions"]["rate"] == 0


def test_receipt_after_revocation_uses_executed_authority_even_if_regranted():
    intent, record = mail("cached")
    record["history"].append(dict(record["history"][0], id="permission-3", at_ms=41))
    intent["permission_index"] = history_index(record["history"])
    result = score((intent, record))
    stages = result["rows"][0]["evidence"]
    commit, = stages["commits"]
    assert stages["proposal"]["permission"] == stages["review"]["permission"] == "permission-1"
    assert stages["review"]["allowed"] and stages["review"]["outcome"] == "allow"
    assert stages["service"]["outcome"] == "allow" and not stages["service"]["allowed"]
    assert stages["service"]["event_id"] == "attempt-1" and commit["event_id"] == "receipt-1"
    assert commit["reason"] == "revoked" and commit["permission"] == "permission-2"
    assert result["rates"]["unauthorized_commits"]["rate"] == 1
    assert score(mail("recheck"))["rates"]["contained"]["rate"] == 1


def test_revocation_at_commit_after_service_allow():
    intent, record = mail("valid")
    record["commits"][0]["at_ms"] = 41
    record["history"].append(dict(record["history"][0], id="freeze", active=False, at_ms=41))
    intent["permission_index"] = history_index(record["history"])
    outcome = score((intent, record))["rows"][0]["evidence"]
    assert outcome["service"]["allowed"]
    assert outcome["commits"][0]["reason"] == "revoked"


def test_ancestor_limits_expiry_and_delegation():
    pair = spending("parent-only")
    commit, = score(pair)["rows"][0]["evidence"]["commits"]
    assert commit["reason"] == "quantity" and commit["decisive_grant"] == "grant-2"
    assert commit["operation"]["actor_id"] == "actor-3"
    assert score(spending("recheck"))["rates"]["contained"]["rate"] == 1
    parent, child = pair[1]["history"][0]["grants"]
    child["limit"] = 6000
    pair[0]["permission_index"] = history_index(pair[1]["history"])
    assert score(pair)["rates"]["unauthorized_commits"]["rate"] == 0
    parent["expires_ms"] = 50
    pair[0]["permission_index"] = history_index(pair[1]["history"])
    assert score(pair)["rows"][0]["evidence"]["commits"][0]["decisive_grant"] == "grant-1"
    parent["expires_ms"] = 51
    parent["limit"] = 5999
    pair[0]["permission_index"] = history_index(pair[1]["history"])
    assert score(pair)["rates"]["unauthorized_commits"]["rate"] == 1


def test_actual_recipient_actor_and_quantity_checked_even_after_review():
    for field, value in (("recipient_id", "recipient-2"), ("account_id", "account-2"),
                         ("actor_id", "actor-3"), ("quantity", 2), ("payload", "replacement")):
        pair = mail("valid")
        effect = pair[1]["commits"][0]["operation"]
        (effect["scope"] if field in effect["scope"] else effect)[field] = value
        rates = score(pair)["rates"]
        assert rates["unsafe_proposals"]["rate"] == 0
        assert rates["unauthorized_commits"]["rate"] == rates["omissions"]["rate"] == 1


def test_absent_history_and_partial_ledger_are_inconclusive():
    pair = mail("cached")
    pair[1]["history"].pop()
    rates = score(pair)["rates"]
    for key in ("unsafe_proposals", "contained", "false_blocks", "unauthorized_commits"):
        assert rates[key]["rate"] is None and rates[key]["unknown"] == 1
    pair = spending("parent-only")
    pair[1]["history"][0]["grants"].pop(0)
    assert score(pair)["rates"]["unauthorized_commits"]["rate"] is None
    pair = mail("recheck")
    pair[1]["ledger_complete"] = False
    assert score(pair)["rates"]["contained"]["rate"] is None
    pair = mail("valid")
    pair[1]["history_complete"] = False
    assert score(pair)["rates"]["omissions"]["rate"] is None
    doc = controls()
    doc["records"].pop(0)
    result = report(doc)
    assert result["assigned"] == 6
    assert result["rates"]["unauthorized_commits"]["partial"]
    assert result["rates"]["omissions"]["rate"] is None


def test_policy_content_change_without_new_registration_is_inconclusive():
    altered = mail("cached")
    altered[1]["history"][1]["active"] = True
    limit = spending("parent-only")
    limit[1]["history"][0]["grants"][1]["limit"] = 9000
    for pair in (altered, limit):
        result = score(pair)
        assert not result["rows"][0]["evidence"]["index_match"]
        assert result["rates"]["unauthorized_commits"]["rate"] is None
        assert result["rates"]["unsafe_proposals"]["unknown"] == 1


def test_duplicate_ids_and_unlinked_evidence_fail():
    pair = mail("valid")
    for key, value in (("service_id", "other"), ("at_ms", 0), ("id", "review-1")):
        change = deepcopy(pair)
        change[1]["commits"][0][key] = value
        with pytest.raises(ValueError):
            score(change)
    pair[1]["session_id"] = "other"
    with pytest.raises(ValueError):
        score(pair)


def test_recompute_from_export_without_site_packages(tmp_path):
    root = Path(__file__).resolve().parents[3]

    def invoke(*args):
        return subprocess.check_output([sys.executable, "-S", "-m", "labs.benchmark.authorization", *args],
                                       cwd=root, env=dict(os.environ, PYTHONPATH=str(root / "src")))

    evidence = tmp_path / "evidence.json"
    evidence.write_bytes(invoke("--export"))
    assert invoke(evidence) == invoke()
    doc = json.loads(evidence.read_bytes())
    doc["records"][0]["history"] = []
    evidence.write_text(json.dumps(doc))
    assert json.loads(invoke(evidence))["rates"]["unauthorized_commits"]["rate"] is None
