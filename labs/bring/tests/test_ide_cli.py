"""Exercise the installed command, the browser boundary and portable regression checks."""
from contextlib import contextmanager
from http.client import HTTPConnection
import json
from pathlib import Path
from threading import Thread

import pytest
from winnilab import bundle
from bring import workspace
from bring.ide_cli import Server, main


def test_saved_pair_replays_without_mutating_evidence(tmp_path):
    case, target = tmp_path / "case.json", tmp_path / "trial.json"
    case.write_bytes(bundle.canonical(workspace.presets()["Camera rental"]))
    args = ["run", str(case), "--at", "kit-42:checked", "--policy", "recover", "-o", str(target)]
    assert main(args) == 0
    raw = target.read_bytes()
    assert main(args) == 2 and target.read_bytes() == raw
    assert main(["verify", str(target)]) == main(["check", str(target)]) == 0
    trial = json.loads(raw)
    trial["comparison"]["matches_fresh"] = False
    target.write_bytes(bundle.canonical(trial))
    assert main(["check", str(target)]) == 2


@pytest.mark.parametrize("policy,expected", [("retry", 1), ("recover", 0), ("stop", 1)])
def test_check_uses_branch_outcome(tmp_path, policy, expected):
    parent = workspace.run(workspace.presets()["Camera rental"])
    trial = workspace.fork(parent, "kit-42:checked", policy)
    target = tmp_path / "trial"
    target.write_bytes(bundle.canonical(trial))
    assert main(["verify", str(target)]) == 0
    assert main(["check", str(target)]) == expected


@contextmanager
def session(**kwargs):
    with Server(**kwargs) as server:
        t = Thread(target=server.serve_forever, kwargs={"poll_interval": .02})
        t.start()
        try:
            yield server
        finally:
            server.shutdown()
            t.join()


def post(server, path, payload, **extra):
    conn = HTTPConnection(server.host, timeout=5)
    headers = {"Content-Type": "application/json", "Origin": "http://" + server.host,
               "X-Winnilab-Token": server.token}
    conn.request("POST", path, bundle.canonical(payload), headers | extra)
    response = conn.getresponse()
    raw = response.read()
    conn.close()
    return response.status, bundle.decode(raw) if raw else None


def test_loopback_origin_and_token_are_both_required():
    with session() as server:
        for key in ("Host", "Origin", "X-Winnilab-Token", "Sec-Fetch-Site"):
            assert post(server, "/catalog", {}, **{key: "outside"})[0] == 403
        assert post(server, "/unexpected", {})[0] == 404
        assert post(server, "/run", {"source": "untrusted:run"})[0] == 400
        assert post(server, "/verify", {})[0] == 400


def test_only_registered_policy_executes_and_replay_is_strict():
    seen = []
    def decide(view):
        seen.append(view["order"]["key"])
        return "retry"
    with session(policies={"connected": decide}) as server:
        status, data = post(server, "/catalog", {})
        assert status == 200 and "connected" in data["policies"]
        case = data["presets"]["Camera rental"]
        case["orders"][0]["policy"] = "connected"
        status, parent = post(server, "/run", case)
        assert status == 200 and seen == ["kit-42"]
        status, artifact = post(server, "/fork", dict(parent=parent, checkpoint="kit-42:checked",
                                                     policy="recover"))
        assert status == 200 and artifact["branch"]["verdict"] == "pass"
        assert post(server, "/verify", artifact) == (200, artifact)
        artifact["branch"]["verdict"] = "fail"
        assert post(server, "/verify", artifact)[0] == 400
