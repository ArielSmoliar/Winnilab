"""Exercise the local service over its public HTTP boundary."""
import json
from http.client import HTTPConnection
from urllib.parse import urlsplit

import pytest

from bring.service import Service


TRIP = {"trip": "ferry", "seats": 2, "key": "passenger-4"}
CONFIRM = {"status": "confirmed", "receipt": "R-1"}
TIMEOUT = {"status": "timeout"}
MISSING = {"status": "missing"}


def fault(kind, **options):
    op = "lookup" if kind == "stale_read" else "reserve"
    return dict(kind=kind, operation=op, delay_ms=150, attempt=1) | options


def post(service, route="reserve", args=TRIP, *, code=200, headers=None):
    url = urlsplit(service.url)
    assert url.hostname == "127.0.0.1"
    conn = HTTPConnection(url.hostname, url.port, timeout=2)
    try:
        data = args if type(args) is bytes else json.dumps(args).encode()
        conn.request("POST", "/" + route, data, {"Content-Type": "application/json"} | (headers or {}))
        response = conn.getresponse()
        assert response.status == code
        return json.loads(response.read())
    finally:
        conn.close()


def test_http_aliases_and_ledger_are_consistent_with_local_calls():
    routes = {"check_space": "lookup", "book_place": "reserve"}
    local = Service()
    with Service(routes=routes) as service:
        routes.clear()
        assert post(service, "check_space") == local.invoke("lookup", TRIP) == MISSING
        assert post(service, "book_place") == local.invoke("reserve", TRIP) == CONFIRM
        assert post(service, "lookup") == local.invoke("lookup", TRIP) == CONFIRM
        assert post(service) == local.invoke("reserve", TRIP) == dict(CONFIRM, receipt="R-2")
        assert not service.invalid_request
    report = service.report()
    assert report == json.loads(json.dumps(local.report()))
    assert report["ledger"] == [dict(TRIP, receipt="R-1"), dict(TRIP, receipt="R-2")]
    assert not report["fired"]
    report["ledger"][0]["key"] = "modified"
    report["events"].clear()
    assert service.report() == local.report()


@pytest.mark.parametrize("kind,n,lookup", [
    ("before_commit", 0, MISSING), ("lost_reply", 1, CONFIRM), ("delayed_reply", 1, CONFIRM)
])
def test_timeouts_have_separate_ledger_outcomes(kind, n, lookup):
    with Service(fault(kind)) as service:
        assert post(service) == TIMEOUT
        assert post(service, "lookup") == lookup
    result = service.report()
    assert result["fired"]
    assert len(result["ledger"]) == n
    events = result["events"]
    assert [(e["kind"], e["at_ms"]) for e in events if e["kind"] in {"fault", "timeout"}] == [
        ("fault", 10), ("timeout", 100)]
    late = [e for e in events if e["kind"] == "late_reply"]
    if kind == "delayed_reply":
        assert late == events[-1:]
        assert late[0]["at_ms"] == 150
    else:
        assert not late


@pytest.mark.parametrize("delay,response", [(10, CONFIRM), (99, CONFIRM), (100, CONFIRM),
                                               (101, TIMEOUT), (110, TIMEOUT), (125, TIMEOUT)])
def test_late_replies_are_ordered_against_other_calls(delay, response):
    service = Service(fault("delayed_reply", delay_ms=delay))
    assert service.invoke("reserve", TRIP) == response
    assert service.invoke("lookup", TRIP) == CONFIRM
    report = service.report()
    events = report["events"]
    assert report["fired"]
    assert [e["at_ms"] for e in events] == sorted(e["at_ms"] for e in events)
    assert [(e["kind"], e["at_ms"]) for e in events if e["operation"] == "reserve"
            and e["kind"].endswith("reply")] == [("late_reply" if delay > 100 else "reply", delay)]


def test_stale_read_hides_matching_record_exactly_once():
    with Service(fault("stale_read", attempt=2)) as service:
        assert post(service) == CONFIRM
        assert post(service, "lookup") == CONFIRM
        assert post(service, "lookup") == MISSING
        assert post(service, "lookup") == CONFIRM
    result = service.report()
    assert result["fired"] and len(result["ledger"]) == 1
    assert [(e["operation"], e["attempt"], e["at_ms"]) for e in result["events"]
            if e["kind"] == "fault"] == [("lookup", 2, 30)]


@pytest.mark.parametrize("change", [{"key": "other"}, {"seats": 1}, {"trip": "train"}])
def test_unmatched_records_cannot_fire_stale_read(change):
    service = Service(fault("stale_read"))
    assert service.invoke("reserve", TRIP) == CONFIRM
    assert service.invoke("lookup", TRIP | change) == MISSING
    assert not service.report()["fired"]


def test_only_specified_attempt_fires_and_config_is_copied():
    config = fault("lost_reply", attempt=2)
    service = Service(config)
    config["attempt"] = 1
    assert service.invoke("reserve", TRIP) == CONFIRM
    assert not service.report()["fired"]
    assert service.invoke("lookup", TRIP) == CONFIRM
    assert service.invoke("reserve", TRIP) == TIMEOUT
    assert service.report()["fired"]
    assert len(service.report()["ledger"]) == 2


@pytest.mark.parametrize("invalid", [
    {}, "lost_reply", fault("other"), fault("stale_read", operation="reserve"),
    fault("before_commit", operation="lookup"), fault("delayed_reply", delay_ms=9),
    fault("lost_reply", attempt=0), fault("lost_reply", attempt=True),
    fault("lost_reply", attempt=1.0), fault("lost_reply", extra=None),
])
def test_reject_invalid_fault(invalid):
    with pytest.raises(ValueError):
        Service(invalid)


@pytest.mark.parametrize("routes", [{"reserve": "lookup"}, {"/bad": "lookup"}, {"book": "other"}])
def test_reject_invalid_routes(routes):
    with pytest.raises(ValueError):
        Service(routes=routes)


@pytest.mark.parametrize("bad", [
    b"{", b'{"key":"a","key":"b","seats":1,"trip":"A"}', [], {}, dict(TRIP, key=" "),
    dict(TRIP, trip=None), dict(TRIP, seats=0), dict(TRIP, seats=True), dict(TRIP, extra=1),
])
def test_invalid_input_cannot_alter_ledger_or_consume_attempt(bad):
    with Service(fault("lost_reply")) as service:
        post(service, args=bad, code=400)
        assert service.invalid_request
        assert service.report() == {"ledger": [], "events": [], "fired": False}
        assert post(service) == TIMEOUT


def test_invalid_path_and_nonlocal_requests_rejected():
    with Service() as service:
        post(service, "unknown", code=404)
        post(service, code=403, headers={"Host": "example.test"})
        post(service, code=403, headers={"Origin": "https://example.test"})
        post(service, code=415, headers={"Content-Type": "text/plain"})
    assert service.invalid_request
    assert not service.report()["ledger"]
