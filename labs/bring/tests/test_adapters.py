"""Real local SDK dispatch with synthetic tools. No credentials or network."""
import asyncio
import socket

from agents import Agent as OpenAIAgent, function_tool
from google.adk.agents import Agent as GoogleAgent
import pytest

from bring import adk, openai


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def denied(*args, **kwargs):
        pytest.fail("SDK must not use the network")

    monkeypatch.setattr(socket.socket, "connect", denied)
    monkeypatch.setattr(socket, "getaddrinfo", denied)
    for key in ("GOOGLE_API_KEY", "GEMINI_API_KEY", "OPENAI_API_KEY"):
        monkeypatch.delenv(key, raising=False)


def imported(module, *tools):
    if module is adk:
        return GoogleAgent(name="pass_agent", model="offline", tools=list(tools))
    return OpenAIAgent(name="pass_agent", tools=[function_tool(t) for t in tools])


@pytest.mark.parametrize("module", [adk, openai])
def test_rebind_and_isolate_concurrent_runs(module):
    def availability(key: str) -> dict:
        pytest.fail("Production tool invoked")

    def claim(key: str) -> dict:
        pytest.fail("Production tool invoked")

    agent = imported(module, availability, claim)
    original_tools = agent.tools[:]
    original_model = agent.model

    async def run(key):
        calls = [("availability", key), ("claim", key), ("claim", key)]
        seen = []

        def service(name, arg):
            seen.append((name, arg))
            return [{}, {"status": "timeout"}, {"receipt": arg}][len(seen) - 1]

        replies = await module.dispatch(agent, calls, service)
        assert seen == calls
        assert replies == [{}, {"status": "timeout"}, {"receipt": key}]
        return replies

    async def pair():
        left, right = await asyncio.gather(run("left"), run("right"))
        assert left != right
        assert left == await run("left")

    asyncio.run(pair())
    assert agent.tools == original_tools
    assert agent.model is original_model


@pytest.mark.parametrize("module", [adk, openai])
def test_reject_before_first_effect(module):
    def blocked(key: str) -> dict:
        pytest.fail("Live tool invoked")

    def extra(key: str, amount: int) -> dict:
        pytest.fail("Incompatible tool invoked")

    def no_effects(*args):
        pytest.fail("Invalid plan must not reach simulated service")

    calls = [("blocked", "first")]
    for agent, plan in (
        (imported(module, blocked), calls + [("missing", "second")]),
        (imported(module, blocked, extra), calls),
        (imported(module, blocked, blocked), calls),
        (imported(module, blocked), [("blocked", 3)]),
        (imported(module, blocked), []),
    ):
        with pytest.raises(ValueError):
            asyncio.run(module.dispatch(agent, plan, no_effects))

    agent = module.example()
    if module is adk:
        agent.before_agent_callback = no_effects
    else:
        agent.tools[1].needs_approval = True
    with pytest.raises(ValueError):
        asyncio.run(module.dispatch(agent, [("lookup", "x")], no_effects))
