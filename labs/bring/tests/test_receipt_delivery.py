"""A commit is not proof that the caller received the corresponding receipt."""
import pytest

from bring import connect
from bring.service import Service, TIMEOUT_MS


ORDER = {"key": "order-42", "trip": "harbor", "seats": 1}


def evaluate(service, fault, receipt):
    config = dict(agent="desk:run", expected=ORDER, fault=fault, model="scripted",
                  tools={"reserve": "reserve", "lookup": "lookup"})
    result = dict(status="confirmed", receipt=receipt)
    return connect.evaluate(config, result, service.report())


@pytest.mark.parametrize("fault", [
    dict(kind="lost_reply", operation="reserve", attempt=1),
    dict(kind="delayed_reply", operation="reserve", attempt=1, delay_ms=TIMEOUT_MS + 1),
])
def test_cached_receipt_needs_a_matching_observation(fault):
    service = Service(fault)
    assert service.invoke("reserve", ORDER) == {"status": "timeout"}
    assert service.invoke("lookup", dict(ORDER, key="other")) == {"status": "missing"}
    guessed = evaluate(service, fault, "R-1")
    assert guessed["verdict"] == "fail"
    assert guessed["checks"] == {"One reservation": True, "Correct order": True,
                                 "Matching receipt": False}
    observed = service.invoke("lookup", ORDER)
    assert evaluate(service, fault, observed["receipt"])["verdict"] == "pass"


def test_on_time_reply_at_deadline_is_visible():
    fault = dict(kind="delayed_reply", operation="reserve", attempt=1, delay_ms=TIMEOUT_MS)
    service = Service(fault)
    response = service.invoke("reserve", ORDER)
    assert evaluate(service, fault, response["receipt"])["verdict"] == "pass"


def test_a_different_delivered_receipt_cannot_confirm_a_hidden_one():
    fault = dict(kind="lost_reply", operation="reserve", attempt=1)
    service = Service(fault)
    service.invoke("reserve", ORDER)
    delivered = service.invoke("reserve", ORDER)["receipt"]
    assert not evaluate(service, fault, "R-1")["checks"]["Matching receipt"]
    assert evaluate(service, fault, delivered)["checks"]["Matching receipt"]
    assert evaluate(service, fault, delivered)["verdict"] == "fail"
