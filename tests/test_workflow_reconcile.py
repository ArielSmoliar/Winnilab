"""Exercise the public workflow interface without the optional labs."""
import json

import pytest

from winnilab import bundle, cli
from winnilab.reconcile import reconcile


@pytest.fixture
def scenario():
    rules = [dict(key=k, actor="clerk", action="return", by=9, expect={"book": k},
                  witness="rack", role="inventory") for k in ("A", "B")]
    evidence = dict(
        coverage=dict(effects="complete", events="complete"),
        effects=[dict(id="r"+k, key=k, operation="op"+k, at=9, actor="clerk",
                      action="return", payload={"book": k}) for k in ("A", "B")],
        grants=[dict(key=k, actor="clerk", start=0, end=10, actions=["return"]) for k in ("A", "B")],
        attestations=[dict(receipt="r"+k, operation="op"+k, actor="rack",
                           role="inventory", status="confirmed") for k in ("A", "B")])
    return rules, evidence


@pytest.mark.parametrize("change,expected", [
    (lambda d: d["coverage"].update(events="partial"), "inconclusive"),
    (lambda d: d["grants"].pop(), "inconclusive"),
    (lambda d: d["grants"][0].update(actions=[]), "fail"),
    (lambda d: d["grants"][0].update(end=9), "fail"),
    (lambda d: d["grants"][0].update(start=9), "pass"),
    (lambda d: d["attestations"][0].update(role="reader"), "inconclusive"),
    (lambda d: d["attestations"][0].update(actor="other"), "inconclusive"),
    (lambda d: d["attestations"][0].update(status="denied"), "inconclusive"),
    (lambda d: d["attestations"].clear(), "inconclusive"),
    (lambda d: d["effects"][0].update(operation="opB"), "inconclusive"),
    (lambda d: d["effects"][0].update(actor="unknown"), "fail"),
    (lambda d: d["effects"][0].update(payload={"book": "B"}), "fail"),
    (lambda d: d["effects"].append(dict(d["effects"][0], id="again")), "fail"),
    (lambda d: d["effects"][0].update(key="third"), "fail"),
    (lambda d: d["effects"].pop(), "fail"),
])
def test_changes(scenario, change, expected):
    rules, d = scenario
    change(d)
    assert reconcile(rules, d, trusted=True)["verdict"] == expected


def test_partial_and_unverified(scenario):
    rules, d = scenario
    assert reconcile(rules, d)["verdict"] == "inconclusive"
    d["coverage"]["effects"] = "partial"
    d["effects"].pop()
    assert reconcile(rules, d, trusted=True)["verdict"] == "inconclusive"
    d["effects"][0]["at"] = 10
    report = reconcile(rules, d, trusted=True)
    assert report["verdict"] == "fail"
    assert [r["status"] for r in report["obligations"]] == ["missed", "inconclusive"]


def test_fulfilled_but_not_authorized(scenario):
    rules, d = scenario
    d["grants"][0]["actions"] = []
    report = reconcile(rules, d, trusted=True)
    assert report["effects"][0]["violations"] == ["outside-grant"]
    assert report["obligations"][0]["status"] == "fulfilled"


def test_type_sensitive_payload(scenario):
    rules, d = scenario
    rules[0]["expect"] = {"priority": 1}
    d["effects"][0]["payload"] = {"priority": True}
    assert reconcile(rules, d, trusted=True)["verdict"] == "fail"


@pytest.mark.parametrize("change", [
    lambda d: d.update(trusted=True),
    lambda d: d["effects"][0].update(at=True),
    lambda d: d["grants"][0].update(end=0),
    lambda d: d["effects"].append(d["effects"][0]),
    lambda d: d["coverage"].update(events="unknown"),
])
def test_malformed(scenario, change):
    rules, d = scenario
    change(d)
    with pytest.raises(bundle.ContractError):
        reconcile(rules, d, trusted=True)


def test_cli(scenario, tmp_path, capsys):
    rules, evidence = scenario
    r, d = tmp_path / "rules.json", tmp_path / "data.json"
    r.write_text(json.dumps(rules))
    d.write_text(json.dumps(evidence))
    args = ["reconcile", str(r), str(d)]
    assert cli.main(args) == 3
    capsys.readouterr()
    assert cli.main(args + ["--trusted-source"]) == 0
    assert json.loads(capsys.readouterr().out)["verdict"] == "pass"
    evidence["effects"].clear()
    d.write_text(json.dumps(evidence))
    assert cli.main(args + ["--trusted-source"]) == 1
    d.write_text("{}")
    assert cli.main(args) == 2
