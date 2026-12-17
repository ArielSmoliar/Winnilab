"""Contract tests against the installed Google ADK runner."""
import asyncio
from hashlib import sha256
import socket

import pytest
from google.adk.agents import Agent

from winnilab import bundle
from winnilab_lab.adapter import execute, run_agent
from winnilab_lab.agent import reserve, root_agent
from winnilab_lab.cli import main, verify

CASE = dict(service="ferry", policy="local", fault="after")


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def blocked(*args, **kwargs):
        pytest.fail("External network access attempted")
    monkeypatch.setattr(socket.socket, "connect", blocked)
    monkeypatch.setattr(socket, "getaddrinfo", blocked)
    for variable in ("GOOGLE_API_KEY", "GEMINI_API_KEY", "GOOGLE_APPLICATION_CREDENTIALS"):
        monkeypatch.delenv(variable, raising=False)


@pytest.mark.parametrize("service", ["ferry", "workshop"])
@pytest.mark.parametrize("policy", ["local", "shared"])
@pytest.mark.parametrize("fault", ["after", "before", "none"])
def test_real_dispatch(service, policy, fault):
    options = dict(service=service, policy=policy, fault=fault)
    run = execute(**options)
    assert run == execute(**options)
    assert run["framework_version"] == "1.28.0" and run["model"] == "scripted"
    failure = fault == "after" and policy == "local"
    assert run["status"] == ("fail" if failure else "pass")
    assert run["calls"] == (2 if fault == "after" else 1)
    assert run["attempts"] == (1 if fault == "none" else 2)
    exchanges = run["exchanges"]
    assert run["adk_events"] == len(exchanges) == 2 * run["attempts"] + 1
    assert exchanges[0] == {"type": "call", "name": "reserve", "arguments": {"key": "k-17"}}
    if fault != "none":
        assert exchanges[1]["result"] == {"status": "timeout", "receipt": None}
        assert exchanges[2]["arguments"] == {"key": "k-17" if policy == "shared" else "k-28"}
    assert exchanges[-2]["result"]["receipt"] == run["receipt"]
    assert exchanges[-1] == {"type": "final"}
    assert root_agent.tools == [reserve] and root_agent.model == "gemini-flash-latest"


def test_port_unchanged_agent():
    def claim(key: str) -> dict:
        """Claim one pass."""
        pytest.fail("The original function must never run")

    agent = Agent(name="pass_agent", model="gemini-flash-latest",
                  instruction="Reserve a pass.", tools=[claim])
    with pytest.raises(ValueError, match="Map exactly"):
        asyncio.run(run_agent(agent, **CASE))
    profiles = set()
    for service in ("ferry", "workshop"):
        result = asyncio.run(run_agent(agent, tool_name="claim", service=service,
                                       policy="shared", fault="after"))
        assert result["status"] == "pass" and result["tool"] == "claim"
        assert result["exchanges"][0]["name"] == "claim"
        profiles.add(result["agent_digest"])
    assert agent.tools == [claim] and agent.instruction == "Reserve a pass."
    assert len(profiles) == 1


def test_reject_unsupported_components():
    async def dynamic(context):
        pytest.fail("Unexpected instruction provider")

    def numeric(key: int) -> int:
        return key

    def kwargs(**key: str) -> dict:
        return key

    def positional(key: str, /) -> dict:
        return {}

    for fn in (numeric, kwargs, positional):
        agent = Agent(name="bad", tools=[fn])
        with pytest.raises(ValueError, match="signature"):
            asyncio.run(run_agent(agent, tool_name=fn.__name__, **CASE))
    for changes in (dict(global_instruction=dynamic), dict(before_agent_callback=dynamic),
                    dict(tools=[reserve, numeric]), dict(instruction=dynamic)):
        with pytest.raises(ValueError, match="plain ADK"):
            asyncio.run(run_agent(root_agent.model_copy(update=changes), **CASE))


def test_cli_reproduces_failure_without_overwriting(tmp_path):
    path = tmp_path / "result.json"
    assert main(["run", "-o", str(path)]) == 1
    assert main(["run", "--policy", "shared", "-o", str(path)]) == 2
    assert main(["verify", str(path)]) == 0
    assert verify(path, execute)["status"] == "fail"
    assert main(["run", "--policy", "shared"]) == 0


def test_reject_edited_and_oversized_traces(tmp_path):
    path = tmp_path / "trace.json"
    result = execute(**CASE)
    path.write_bytes(bundle.canonical(result).ljust(256 * 1024 + 1) + b"junk")
    with pytest.raises(ValueError, match="256 KiB"):
        verify(path, execute)
    result["status"] = "pass"
    path.write_bytes(bundle.canonical(result))
    with pytest.raises(ValueError, match="checksum"):
        verify(path, execute)
    del result["digest"]
    result["digest"] = sha256(bundle.canonical(result)).hexdigest()
    path.write_bytes(bundle.canonical(result))
    with pytest.raises(ValueError, match="differs"):
        verify(path, execute)
