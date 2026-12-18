"""Browser controls select a fault and call boundary for preselected agents only."""
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import socket
from threading import Thread

import pytest

import bring
from bring import reliability, studio_server
from winnilab import bundle


APP = """
from pathlib import Path
import os

def write(key, trip, seats):
    raise AssertionError("live write")
def read(key, trip, seats):
    raise AssertionError("live read")

def book(tools, key, trip, seats, accept_lookup):
    with Path("invocations").open("a") as stream:
        print(os.getpid(), accept_lookup, file=stream)
    first = tools["write"](key, trip, seats)
    found = tools["read"](key, trip, seats)
    if first["status"] == "confirmed":
        return first
    if accept_lookup and found["status"] == "confirmed":
        return found
    return tools["write"](key, trip, seats)
"""

REQUEST = b'{"fault":"delayed_reply","after":2}'


@pytest.fixture
def local(tmp_path, monkeypatch):
    imports = [str(Path(module.__file__).resolve().parents[1]) for module in (bring, bundle)]
    monkeypatch.setenv("PYTHONPATH", os.pathsep.join(imports))
    monkeypatch.chdir(tmp_path)
    Path("schedule.py").write_text(APP)
    config = dict(agent="schedule:book", tools_param="tools", model="scripted",
                  tools={"write": "reserve", "read": "lookup"}, fault=None,
                  expected=dict(key="ref-8", trip="Weekend workshop", seats=2))
    with studio_server._Loopback(("127.0.0.1", 0), studio_server.Handler) as server:
        server.agents = tuple(dict(config, kwargs={"accept_lookup": value}) for value in (False, True))
        server.host = f"127.0.0.1:{server.server_port}"
        server.token = "issued-token"
        server.page = b"local studio"
        worker = Thread(target=server.serve_forever, args=(0.01,), daemon=True)
        worker.start()
        try:
            yield server
        finally:
            server.shutdown()
            worker.join()


def request(server, body=REQUEST, *, change=None, duplicate=None, path="/run"):
    headers = {"Host": server.host}
    if body is not None:
        headers.update({"Origin": "http://" + server.host, "X-Studio-Token": server.token,
                        "Content-Type": "application/json", "Content-Length": str(len(body))})
    headers.update(change or {})
    client = HTTPConnection("127.0.0.1", server.server_port, timeout=10)
    try:
        client.putrequest("GET" if body is None else "POST", path, skip_host=True)
        for name, value in headers.items():
            if value is not None:
                client.putheader(name, value)
        if duplicate:
            client.putheader(duplicate, headers[duplicate])
        client.endheaders(body)
        if body and headers.get("Content-Length") == str(len(body) + 1):
            client.sock.shutdown(socket.SHUT_WR)  # Deliver EOF on the deliberately short body.
        response = client.getresponse()
        return response.status, response.headers, response.read()
    finally:
        client.close()


def test_page_bound_to_local_host(local):
    status, headers, body = request(local, None, path="/")
    assert (status, body) == (200, local.page)
    assert headers["Cache-Control"] == "no-store"
    assert "frame-ancestors 'none'" in headers["Content-Security-Policy"]
    assert request(local, None, path="/", change={"Host": "example.com"})[0] == 404
    assert request(local, None, path="/run")[0] == 404


def test_reject_untrusted_requests_before_execution(local):
    invalid = [
        {"Host": "example.com"}, {"Origin": None}, {"Origin": "https://example.com"},
        {"X-Studio-Token": None}, {"X-Studio-Token": "unrecognized"},
        {"Content-Type": "text/plain"}, {"Transfer-Encoding": "chunked"},
    ]
    for change in invalid:
        assert request(local, change=change)[0] == 403
    for field in ("Host", "Origin", "X-Studio-Token", "Content-Type"):
        assert request(local, duplicate=field)[0] == 403
    assert request(local, path="/")[0] == 403
    assert not Path("invocations").exists()


def test_reject_invalid_body_and_extra_parameters(local):
    for size in (None, "0", "-1", "257", str(len(REQUEST) + 1)):
        assert request(local, change={"Content-Length": size})[0] == 400
    assert request(local, duplicate="Content-Length")[0] == 400
    for body in (b"{", b"[]", b'{"fault":"normal","after":1,"after":2}', b""):
        assert request(local, body)[0] == 400
    for override in ({"agent": "other:run"}, {"kwargs": {}}, {"fault": {"kind": "lost_reply"}},
                     {"after": True}, {"after": 0}, {"after": 3}, {"fault": "unknown"}):
        body = json.dumps(dict(json.loads(REQUEST), **override)).encode()
        assert request(local, body)[0] == 400
    assert not Path("invocations").exists()


def test_browser_exercises_configured_apps_in_new_process_per_run(local):
    for body, expected in [(REQUEST, "fail"), (b'{"fault":"normal","after":1}', "pass")]:
        status, _, data = request(local, body)
        assert status == 200, data
        report = reliability.verify(bundle.decode(data))
        assert report["baseline"]["verdict"] == expected
        assert report["candidate"]["verdict"] == "pass"
        assert report["after"] == json.loads(body)["after"]
        assert report["baseline"]["agent"] == "schedule:book"
        if body == REQUEST:
            assert report["candidate"]["fault"] == dict(kind="delayed_reply", operation="reserve",
                                                       attempt=1, delay_ms=150)
        else:
            assert report["candidate"]["fault"] is None
    rows = [line.split() for line in Path("invocations").read_text().splitlines()]
    assert [flag for pid, flag in rows] == ["False", "True", "True"] * 2
    assert len({pid for pid, flag in rows}) == 2
    assert str(os.getpid()) not in {pid for pid, flag in rows}
