"""Viewer HTTP contract. Use the same fixture and validator as the CLI."""
from contextlib import contextmanager
from http.client import HTTPConnection
import json
from pathlib import Path
from threading import Thread

import pytest

from winnilab import bundle, viewer

API = "/api/runs/current"


@pytest.fixture
def history():
    return bundle.load_bundle(Path(__file__).parent / "fixtures/valid.json")


@contextmanager
def serving(history, **options):
    with viewer.create_server(history, **options) as server:
        thread = Thread(target=server.serve_forever, args=(0.01,))
        thread.start()
        try:
            yield server
        finally:
            server.shutdown()
            thread.join()


def request(server, path=API, method="GET", auth=True, **headers):
    if auth:
        headers.setdefault("X-Winnilab-Token", server.url.split("#")[1])
    client = HTTPConnection(*server.server_address, timeout=5)
    try:
        client.request(method, path, headers=headers)
        response = client.getresponse()
        return response.status, response.headers, response.read()
    finally:
        client.close()


def test_loopback_and_static_assets(history):
    with serving(history) as server:
        assert server.server_address[0] == "127.0.0.1"
        assert server.url.startswith(f"http://127.0.0.1:{server.server_port}/#")
        for path in ("/", "/viewer.css", "/viewer.js", "/winni.png"):
            status, headers, content = request(server, path, auth=False)
            assert status == 200
            assert headers["Cache-Control"] == "no-store"
            assert "default-src 'self'" in headers["Content-Security-Policy"]
            assert server.token.encode() not in content
            if path == "/winni.png":
                assert headers["Content-Type"] == "image/png"
                assert content.startswith(b"\x89PNG\r\n\x1a\n")
        for path in ("/../bundle.py", "/__init__.py", "/api/runs/other", API + "?path=/"):
            assert request(server, path)[0] == 404
        assert request(server, method="POST")[0] >= 400


def test_session_boundary(history, capsys):
    with serving(history) as server, serving(history) as other:
        assert request(server, auth=False)[0] == 403
        for overrides in ({"Host": "example.com"}, {"Origin": "null"},
                          {"Origin": other.url.split("/#")[0]},
                          {"Sec-Fetch-Site": "cross-site"}, {"X-Winnilab-Token": other.token}):
            assert request(server, **overrides)[0] == 403
        status, headers, body = request(server, Origin=server.url.split("/#")[0])
        assert status == 200
        assert "Access-Control-Allow-Origin" not in headers
        assert json.loads(body)["events"] == history["events"]
        assert server.token not in str(capsys.readouterr())


def test_neutral_and_compatibility(history):
    history["components"]["booking"] = "future"
    history["integrity_digest"] = bundle.integrity_digest(history)
    with serving(history, neutral=True) as server:
        data = json.loads(request(server)[2])
        assert data["label"] is data["reason"] is None
        assert data["compatible"] is False
        assert data["status"] == "inconclusive"
        assert data["events"] == history["events"]


def test_indexed_pages_include_correct_prior_state(history):
    first = history["events"][0]
    rows = [
        dict(first, id=i, seq=i, logical_id=f"event-{i}",
             changes={"worker": str(i)})
        for i in range(1, bundle.MAX_EVENTS + 1)
    ]
    run = bundle.make_bundle(history["scenario"], rows, history["checks"])
    with serving(run) as server:
        for event_id in (1, 100, 101, 9001, 10000):
            status, _, body = request(server, API + f"?event={event_id}")
            assert status == 200
            data = json.loads(body)
            start = data["start"]
            assert start < event_id <= start + 100
            assert data["before"]["worker"] == (str(start) if start else None)
            assert data["events"] == rows[start:start + 100]
        assert json.loads(request(server)[2])["events"][-1]["id"] == 10000
        for invalid in ("0", "-1", "10001", "1&event=2", "1&size=200"):
            assert request(server, API + "?event=" + invalid)[0] == 404


def test_reject_tampered_data(history):
    history["label"] = "tampered"
    with pytest.raises(bundle.ContractError, match="integrity"):
        viewer.create_server(history)
