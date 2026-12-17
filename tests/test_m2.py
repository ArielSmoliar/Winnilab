from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from http.client import HTTPConnection
import json
from pathlib import Path
from threading import Thread
import socket

import pytest

from winnilab import booking, bundle, cli, recording, viewer
from winnilab.comparison import compare

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples/booking"


@pytest.fixture
def parent():
    return booking.run(bundle.load_scenario(EXAMPLE / "scenario.json"),
                       recordings=recording.load(EXAMPLE / "recordings.json"))


def test_prevent_changed_future_after_rehash(parent):
    parent["scenario"]["rates_cents"][-1] = 30000
    parent["integrity_digest"] = bundle.integrity_digest(parent)
    for policy in ("local", "shared"):
        with pytest.raises(bundle.ContractError, match="control differs"):
            booking.fork(parent, policy)


def test_unmatched_operations_are_not_positional():
    sample = bundle.load_bundle(ROOT / "docs/demos/booking.json")
    # Remove a quote and insert a retry. Reassign every displaced local reference.
    rows = deepcopy(sample["events"])
    removed = rows.pop(7)
    retry = deepcopy(rows[-4])
    retry.update(logical_id="trip-482/reserve.send/attempt/3", attempt=3, id=99,
                 seq=999, at_ms=rows[-4]["at_ms"] + 1)
    rows.insert(-3, retry)
    ids = {e["id"]: i for i, e in enumerate(rows, 1)}
    for i, e in enumerate(rows, 1):
        e["id"] = i
        e["parents"] = [ids.get(n, i-1) for n in e["parents"]]
    changed = bundle.make_bundle(sample["scenario"], rows, sample["checks"])
    report = compare(sample, changed)
    assert report["unmatched"] == {"parent": [removed["logical_id"]], "child": [retry["logical_id"]]}
    assert report["first"]["field"].startswith("parents")
    assert report["child"]["calls"] == 3


def test_cli_offline_and_atomic(tmp_path, monkeypatch, capsys):
    def blocked(*args, **kwargs):
        pytest.fail("outbound access")
    monkeypatch.setattr(socket, "socket", blocked)
    monkeypatch.setattr(socket, "getaddrinfo", blocked)
    source, output = tmp_path / "source", tmp_path / "child"
    assert cli.main(["run", str(EXAMPLE / "scenario.json"), "--recordings",
                     str(EXAMPLE / "recordings.json"), "-o", str(source)]) == 1
    original = source.read_bytes()
    for policy, code in [("local", 1), ("shared", 0)]:
        path = str(tmp_path / policy)
        assert cli.main(["fork", str(source), "--policy", policy, "-o", path]) == code
        saved = bundle.load_bundle(path)
        capsys.readouterr()
        assert cli.main(["replay", path]) == 0
        assert saved["integrity_digest"] in capsys.readouterr().out
        assert cli.main(["compare", str(source), path]) == 0
        assert json.loads(capsys.readouterr().out)["equal"] == (policy == "local")
    def interrupted(*args):
        raise InterruptedError("interrupted")
    monkeypatch.setattr(cli.os, "link", interrupted)
    assert cli.main(["fork", str(source), "--policy", "shared", "-o", str(output)]) == 2
    assert source.read_bytes() == original
    assert {p.name for p in tmp_path.iterdir()} == {"source", "local", "shared"}


def test_session_and_parallel_forks(parent, monkeypatch):
    original = bundle.canonical(parent)
    count = []
    fork = booking.fork
    def counted(*args):
        count.append(1)
        return fork(*args)
    monkeypatch.setattr(booking, "fork", counted)
    with viewer.create_server(parent) as server:
        thread = Thread(target=server.serve_forever, args=(0.01,))
        thread.start()
        def send(data=None, path="/api/forks", **headers):
            connection = HTTPConnection(*server.server_address, timeout=5)
            default = {"X-Winnilab-Token": server.token, "Content-Type": "application/json",
                       "Origin": "http://" + server.host}
            try:
                connection.request("POST" if data else "GET", path,
                                   bundle.canonical(data) if data else None, default | headers)
                response = connection.getresponse()
                return response.status, response.read()
            finally:
                connection.close()
        try:
            request = {"policy": "shared", "checkpoint_id": "before-handoff",
                       "parent_digest": parent["integrity_digest"]}
            assert send(request, Origin="null")[0] == 403
            assert send(request, **{"X-Winnilab-Token": "invalid"})[0] == 403
            for field in ("policy", "parent_digest", "checkpoint_id", "unexpected"):
                assert send(request | {field: "bad"})[0] == 400
            assert send(path="/api/export/shared")[0] == 404
            assert not count
            with ThreadPoolExecutor(max_workers=4) as workers:
                responses = list(workers.map(send, [request] * 4))
            assert all(status == 200 and json.loads(body) == {"id": "shared"}
                       for status, body in responses)
            assert count == [1]
            assert send(path="/api/export/shared")[1] == bundle.canonical(fork(parent, "shared"))
            assert bundle.canonical(parent) == original
        finally:
            server.shutdown()
            thread.join()
