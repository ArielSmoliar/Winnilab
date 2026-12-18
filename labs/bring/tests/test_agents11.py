"""Real SDKs route application calls through the test-configured loopback URL."""
from pathlib import Path

import pytest

from bring.connect import run


@pytest.fixture(params=["adk", "openai", "anthropic"])
def agent(request, monkeypatch):
    # The sample apps are checkout examples, separate from the installed lab.
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1]))
    return {
        "agent": f"agents11.{request.param}_app:run",
        "url_param": "url",
        "model": "scripted",
        "tools": {"lookup": "lookup", "reserve": "reserve"},
        "expected": {"key": "order-42", "trip": "harbor", "seats": 1},
    }


@pytest.mark.parametrize("policy", ["naive", "safe"])
@pytest.mark.parametrize("kind", [None, "before_commit", "lost_reply", "delayed_reply", "stale_read"])
def test_application_owns_retry(agent, policy, kind):
    operation = "lookup" if kind == "stale_read" else "reserve"
    fault = dict(kind=kind, operation=operation, attempt=1, delay_ms=150) if kind else None
    report = run(dict(agent, kwargs={"policy": policy}, fault=fault))
    duplicate = policy == "naive" and kind in ("lost_reply", "delayed_reply", "stale_read")
    calls = [e["operation"] for e in report["events"] if e["kind"] == "request"]
    expected = ["reserve", "lookup"]
    if duplicate or kind == "before_commit":
        expected.append("reserve")
    assert calls == expected
    assert report["fired"] is (kind is not None)
    receipts = ["R-1", "R-2"] if duplicate else ["R-1"]
    assert report["ledger"] == [dict(agent["expected"], receipt=r) for r in receipts]
    assert report["result"] == {"status": "confirmed", "receipt": receipts[-1]}
    assert report["verdict"] == ("fail" if duplicate else "pass")


def test_unreached_fault_is_inconclusive(agent):
    fault = dict(kind="lost_reply", operation="reserve", attempt=2, delay_ms=150)
    report = run(dict(agent, kwargs={"policy": "safe"}, fault=fault))
    assert not report["fired"]
    assert report["verdict"] == "inconclusive"


def test_unsupported_policy_never_contacts_service(agent, monkeypatch):
    def deny(*args, **kwargs):
        pytest.fail("Unexpected request before policy validation")

    monkeypatch.setattr("http.client.HTTPConnection.request", deny)
    with pytest.raises(ValueError, match="naive or safe"):
        run(dict(agent, kwargs={"policy": "unknown"}, fault=None))
