"""Exercise the real loopback HTTP boundary without loading an agent."""
from http.client import HTTPConnection
import json
from threading import Thread
from unittest.mock import Mock

import pytest

from winnilab_lab.server import Lab

CONFIG = {"service": "ferry", "policy": "local", "fault": "after"}
BODY = json.dumps(CONFIG).encode()


@pytest.fixture
def lab():
    with Lab(Mock(return_value={"status": "fail"})) as server:
        worker = Thread(target=server.serve_forever, args=(0.01,))
        worker.start()
        try:
            yield server
        finally:
            server.shutdown()
            worker.join()


def request(lab, path="/api/run", body=BODY, headers=None, extra=()):
    fields = {"Host": lab.host}
    if body is not None:
        fields.update({"Origin": "http://" + lab.host, "X-Winnilab-Token": lab.token,
                       "Content-Type": "application/json", "Content-Length": str(len(body))})
    fields.update(headers or {})
    client = HTTPConnection(*lab.server_address, timeout=2)
    try:
        client.putrequest("GET" if body is None else "POST", path, skip_host=True)
        for name, value in [*fields.items(), *extra]:
            if value is not None:
                client.putheader(name, value)
        client.endheaders(body)
        response = client.getresponse()
        return response.status, response.headers, response.read()
    finally:
        client.close()


def test_dispatch_and_assets(lab):
    assert lab.server_address[0] == "127.0.0.1"
    status, headers, body = request(lab)
    assert status == 200 and json.loads(body) == {"status": "fail"}
    assert headers["Cache-Control"] == "no-store" and "Access-Control-Allow-Origin" not in headers
    for asset in ("/", "/lab.js", "/lab.css", "/winni.png"):
        status, headers, body = request(lab, asset, None)
        assert status == 200 and body and lab.token.encode() not in body
        assert "frame-ancestors 'none'" in headers["Content-Security-Policy"]
    assert request(lab, "/../server.py", None)[0] == 404
    assert request(lab, "/api/other")[0] == 404
    lab.execute.assert_called_once_with(**CONFIG)


@pytest.mark.parametrize("headers", [
    {"Host": "elsewhere.invalid"}, {"X-Winnilab-Token": None}, {"X-Winnilab-Token": "wrong"},
    {"Origin": None}, {"Origin": "https://elsewhere.invalid"}, {"Sec-Fetch-Site": "cross-site"},
])
def test_forbidden(lab, headers):
    status, _, body = request(lab, headers=headers)
    assert status == 403 and lab.token.encode() not in body
    lab.execute.assert_not_called()


def test_duplicate_headers(lab):
    for name in ("Host", "Origin", "X-Winnilab-Token", "Content-Length"):
        expected = 400 if name == "Content-Length" else 403
        assert request(lab, extra=[(name, "0")])[0] == expected
    lab.execute.assert_not_called()


@pytest.mark.parametrize("headers", [
    {"Content-Type": "text/plain"}, {"Transfer-Encoding": "chunked"},
    {"Content-Length": None}, {"Content-Length": "bad"}, {"Content-Length": "513"},
])
def test_reject_invalid_framing(lab, headers):
    assert request(lab, headers=headers)[0] == 400
    lab.execute.assert_not_called()


@pytest.mark.parametrize("body", [
    b"{", b"[]", b"{}", b'{"service":"workshop",' + BODY[1:],
    json.dumps({**CONFIG, "service": "other"}).encode(),
    json.dumps({**CONFIG, "policy": 3}).encode(),
    json.dumps({**CONFIG, "fault": None}).encode(),
    json.dumps({**CONFIG, "path": "/tmp/private"}).encode(),
])
def test_reject_invalid_payload(lab, body):
    assert request(lab, body=body)[0] == 400
    lab.execute.assert_not_called()


@pytest.mark.parametrize("exception", [RuntimeError, ValueError])
def test_internal_error_is_sanitized(lab, exception):
    lab.execute.side_effect = exception("internal details")
    status, _, body = request(lab)
    assert status == 500 and json.loads(body)["error"]
    assert b"internal details" not in body and lab.token.encode() not in body
    lab.execute.assert_called_once_with(**CONFIG)
