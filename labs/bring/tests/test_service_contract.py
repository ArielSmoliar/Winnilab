"""A third service authored entirely from the public configuration contract."""
import asyncio
from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

import bring
from bring.transports import connect


PARTS = {
    "state": {"spoke": 6, "rim": 1},
    "tools": {
        "issue_parts": {
            "description": "Pick parts for a repair.",
            "effect": "debit",
            "args": {"key": "job", "item": "part", "quantity": "count"},
            "reply": {"slip": "receipt", "balance": "remaining"},
        },
        "job_status": {
            "description": "Find the latest stock movement for a job.",
            "effect": "lookup",
            "args": {"key": "job"},
            "reply": {"slip": "receipt", "balance": "remaining"},
        },
        "restock": {
            "description": "Return unused parts.",
            "effect": "credit",
            "args": {"key": "job", "item": "part", "quantity": "count"},
            "reply": {"return_id": "receipt", "on_hand": "remaining"},
        },
    },
}
JOB = {"job": "vélo-3"}
PICK = {"part": "spoke", "count": 2, **JOB}


async def repair(transport, fault):
    async with connect(transport, deepcopy(PARTS), fault) as service:
        tools = {tool["name"]: tool for tool in await service.tools()}
        assert tools.keys() == PARTS["tools"].keys()
        schema = tools["issue_parts"]["inputSchema"]
        assert set(schema["required"]) == set(PICK)
        assert schema["properties"]["count"]["type"] == "integer"

        # A rejected call must neither mutate stock nor consume the scheduled fault.
        initial = await service.snapshot()
        for invalid in (True, "2", -1):
            with pytest.raises(ValueError):
                await service.invoke("issue_parts", PICK | {"count": invalid})
        assert await service.snapshot() == initial

        response = await service.invoke("issue_parts", PICK)
        committed = await service.snapshot()
        first = await service.invoke("job_status", JOB)
        second = await service.invoke("job_status", JOB)
        observed = await service.snapshot()
        return tools, response, committed, first, second, observed


@pytest.mark.parametrize("fault", [
    None,
    {"kind": "lost_reply", "operation": "issue_parts", "attempt": 1},
    {"kind": "stale_read", "operation": "job_status", "attempt": 1},
    {"kind": "stale_read", "operation": "job_status", "attempt": 3},
])
def test_repair_observations_and_ledger_match_across_interfaces(fault):
    pytest.importorskip("mcp")
    http = asyncio.run(repair("http", fault))
    assert asyncio.run(repair("mcp", fault)) == http
    _, response, committed, first, second, observed = http

    lost = bool(fault and fault["kind"] == "lost_reply")
    stale = bool(fault and fault["kind"] == "stale_read" and fault["attempt"] == 1)
    assert committed["fired"] is lost
    assert observed["fired"] is (lost or stale)
    assert committed["state"] == observed["state"] == {"spoke": 4, "rim": 1}
    assert committed["ledger"] == observed["ledger"]
    row, = observed["ledger"]
    assert (row["key"], row["item"], row["quantity"]) == (JOB["job"], "spoke", 2)
    assert row["receipt"]
    receipt = {"slip": row["receipt"], "balance": 4}
    assert response == ({"status": "timeout"} if lost else receipt)
    assert first == ({"slip": None, "balance": None} if stale else receipt)
    assert second == receipt


async def restock(transport):
    fault = {"kind": "stale_read", "operation": "job_status", "attempt": 1}
    async with connect(transport, deepcopy(PARTS), fault) as service:
        picked = await service.invoke("issue_parts", PICK)
        returned = await service.invoke("restock", PICK | {"count": 1})
        # A later repair must not leak into the stale view of this job.
        await service.invoke("issue_parts", {"job": "other", "part": "rim", "count": 1})
        previous = await service.invoke("job_status", JOB)
        current = await service.invoke("job_status", JOB)
        assert previous == picked
        assert previous["slip"] != returned["return_id"]
        assert current == {"slip": returned["return_id"], "balance": 5}
        assert returned["on_hand"] == 5
        result = await service.snapshot()
        assert result["fired"] and result["state"] == {"spoke": 5, "rim": 0}
        assert [row["operation"] for row in result["ledger"]] == [
            "issue_parts", "restock", "issue_parts"
        ]
        return result


def test_stale_read_returns_prior_matching_commit_after_a_credit():
    pytest.importorskip("mcp")
    assert asyncio.run(restock("http")) == asyncio.run(restock("mcp"))


def test_cli_verdict_codes_and_report_integrity(tmp_path):
    config = tmp_path / "shop.json"
    config.write_text(json.dumps(PARTS))
    env = dict(os.environ, PYTHONPATH=str(Path(bring.__file__).resolve().parents[1]))

    def run(code, name, *args):
        # HTTP alone must also work for users who have not installed the MCP extra.
        cmd = [sys.executable, "-m", "bring.trial", config.name, "--transport", "http",
               "--item", "spoke", "--qty", "2", "--report", name, *args]
        proc = subprocess.run(cmd, cwd=tmp_path, env=env, text=True, capture_output=True, timeout=15)
        assert proc.returncode == code, proc.stdout + proc.stderr
        assert "Traceback" not in proc.stderr
        if code == 2:
            assert proc.stderr.strip()
            return
        result = json.loads((tmp_path / name).read_text())
        assert result["verdict"] == {0: "pass", 1: "fail", 3: "inconclusive"}[code]
        assert result["match"] is None
        return result["runs"]["http"]

    lost = ("--fault", "lost_reply")
    original = run(1, "before.json", *lost)
    fixed = run(0, "after.json", *lost, "--policy", "recover")
    assert original["state"]["spoke"] == 2 and fixed["state"]["spoke"] == 4
    assert not run(3, "unused.json", *lost, "--attempt", "2")["fired"]

    saved = (tmp_path / "before.json").read_bytes()
    run(2, "before.json")
    assert (tmp_path / "before.json").read_bytes() == saved
    for bad in ("{", json.dumps(PARTS).replace('"spoke": 6', '"spoke": 1, "spoke": 6')):
        config.write_text(bad)
        run(2, "invalid.json")
        assert not (tmp_path / "invalid.json").exists()
