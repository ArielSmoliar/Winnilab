"""Reproduce Living Worlds locally. Only collect() needs the SDK extras.

Validation compares evidence with pinned synthetic controls. It does not
establish the operator's identity, independence or permission to publish.
"""
import asyncio
from datetime import timedelta
from hashlib import sha256
import json
from pathlib import Path
from runpy import run_path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread


ROOT = Path(__file__).resolve().parents[2]
DEMOS = ROOT / "docs" / "demos"
# Freeze the acceptance targets so editing a fixture cannot move the goal.
REFERENCES = {
    "m122.json": "e256e12d63a5b6883aa1b3c69c3d055aedf7e4816b87c4853f5ea2d65bbf6b59",
    "m122-regression.json": "b5264553191b8ea181d0b4ce90241096f1b4d1de01315cccab3c2fdd985a5609",
}
EXIT_CODES = {"ask": 0, "cached": 1, "altered": 2, "incomplete": 3}


def _canonical(value):
    return json.dumps(value, allow_nan=False, sort_keys=True, separators=(",", ":"))


class ControlMismatch(ValueError):
    """Bind a rejected synthetic control to the expected and observed content."""

    def __init__(self, name, expected, observed):
        super().__init__(f"Living Worlds run differs from {name}.")
        self.record = dict(format="winnilab-rejected-control/1", reference=name,
                           expected=sha256(_canonical(expected).encode()).hexdigest(),
                           observed=sha256(_canonical(observed).encode()).hexdigest())


def _references():
    fixtures = {}
    for name, digest in REFERENCES.items():
        text = (DEMOS / name).read_text(encoding="utf-8")
        if sha256(text.encode()).hexdigest() != digest:
            raise ValueError(f"Review changed M12.2 reference {name}.")
        fixtures[name] = json.loads(text)
    return fixtures


def _summary(data, transports, ci):
    population = data["population"]

    def digests(name):
        return {key: row["digest"] for key, row in data[name].items()}

    return {
        "worlds": population["worlds"],
        "executions": population["executions"],
        "days": population["days"],
        "totals": population["totals"],
        "population_digest": sha256(_canonical(population).encode()).hexdigest(),
        "ninety_days": data["ninety_days"],
        "fresh": digests("fresh"),
        "after_day_8": digests("after_day_8"),
        "channels": {**digests("offline_sdk"), **transports},
        "ci": ci,
    }


def validate(result):
    """Reject altered summaries, including booleans masquerading as exit codes."""
    reference = _references()["m122.json"]
    digest = reference["offline_sdk"]["adk"]["digest"]
    expected = _summary(reference, {"http": digest, "mcp": digest}, EXIT_CODES)
    if type(result) is not dict or result.keys() != expected.keys():
        raise ValueError("Missing or unexpected Living Worlds evidence.")
    for key, value in expected.items():
        if _canonical(result[key]) != _canonical(value):
            raise ValueError(f"Living Worlds mismatch in {key}.")


async def _walk(client, expected):
    from bring.living_sdk import cautious

    if {tool["name"] for tool in await client.tools()} != {"observe", "act"}:
        raise ValueError("Expected observe and act tools.")
    current = await client.invoke("observe", {})
    turn = 0
    while not current["done"]:
        if current["turn"] != turn or "truth" in current["view"] or turn >= 100:
            raise ValueError("Unexpected turn or exposed world state.")
        action = {"turn": turn, "action": cautious(current["view"])}
        current = await client.invoke("act", action)
        turn += 1
    if not turn or current["turn"] != turn or current["digest"] != expected["digest"] or (
            _canonical(current["metrics"]) != _canonical(expected["metrics"])):
        raise ValueError("Transport did not reproduce the offline policy.")
    return current["digest"]


async def _transports(expected):
    import mcp
    from bring.living_tools import Session
    from bring.transports import _Http, _Mcp, _http_server

    with _http_server(Session({})) as server:
        thread = Thread(target=server.serve_forever, args=(0.01,), daemon=True)
        thread.start()
        try:
            http_digest = await _walk(_Http(server.server_port), expected)
        finally:
            server.shutdown()
            thread.join()
    params = mcp.StdioServerParameters(
        command=sys.executable, args=["-m", "bring.living", "serve", "mcp"],
        cwd=str(ROOT / "labs" / "bring"))
    async with mcp.stdio_client(params) as streams:
        async with mcp.ClientSession(*streams, read_timeout_seconds=timedelta(seconds=15)) as session:
            await session.initialize()
            mcp_digest = await _walk(_Mcp(session), expected)
    return {"http": http_digest, "mcp": mcp_digest}


def _check_ci(regression):
    from bring import world

    cases = {
        "ask": regression,
        "cached": world.run(),
        "altered": dict(regression, metrics=dict(regression["metrics"], violations=1)),
        "incomplete": world.run(days=1),
    }
    actual = {}
    with TemporaryDirectory() as tmp:
        for name, report in cases.items():
            path = Path(tmp) / f"{name}.json"
            path.write_text(_canonical(report), encoding="utf-8")
            check = subprocess.run(
                [sys.executable, "-m", "bring.living", "check", path],
                cwd=ROOT / "labs" / "bring", timeout=30, capture_output=True, text=True)
            if check.returncode != EXIT_CODES[name]:
                raise ValueError(f"Living Worlds check {name} returned {check.returncode}.")
            if name == "altered":
                if "Living Worlds error:" not in check.stderr:
                    raise ValueError("Modified evidence was not rejected by the verifier.")
            else:
                verdict = {"ask": "pass", "cached": "fail", "incomplete": "inconclusive"}[name]
                expected = dict(verdict=verdict, digest=report["digest"], metrics=report["metrics"])
                if _canonical(json.loads(check.stdout)) != _canonical(expected):
                    raise ValueError(f"Living Worlds check {name} returned the wrong report.")
            actual[name] = check.returncode
    return actual


def collect():
    """Recompute the population, forks, SDK runs, transports and CI controls."""
    if not __debug__:
        raise ValueError("Run Python without -O to enable the M12.2 replay assertions.")
    references = _references()
    verifier = run_path(str(ROOT / "labs" / "bring" / "verify_living.py"))
    try:
        generated = verifier["evidence"]()
    except AssertionError as exc:
        raise ValueError("M12.2 population, replay, fork or SDK control failed.") from exc
    for name, expected in references.items():
        if _canonical(generated.get(name)) != _canonical(expected):
            raise ControlMismatch(name, expected, generated.get(name))
    data = generated["m122.json"]
    channels = asyncio.run(_transports(data["offline_sdk"]["adk"]))
    result = _summary(data, channels, _check_ci(generated["m122-regression.json"]))
    validate(result)
    return result
