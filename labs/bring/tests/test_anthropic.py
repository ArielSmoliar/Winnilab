import asyncio
from copy import deepcopy
import json
import socket

import httpx2
import pytest

from bring import anthropic


def test_real_messages_round_trip_without_external_network(monkeypatch):
    def denied(*args, **kwargs):
        pytest.fail("No DNS or network access is allowed")

    monkeypatch.setattr(socket, "getaddrinfo", denied)
    monkeypatch.setattr(socket.socket, "connect", denied)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "unused")
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "https://unused.invalid")
    sent = []
    original = httpx2.MockTransport.handle_async_request

    async def spy(self, request):
        assert request.url.host == "offline.invalid"
        assert request.url.path == "/v1/messages"
        assert request.headers["authorization"] == "Bearer offline"
        sent.append(json.loads(request.content))
        return await original(self, request)

    monkeypatch.setattr(httpx2.MockTransport, "handle_async_request", spy)
    tools = anthropic.example()
    tools[0].update(name="find", type="custom")
    original_tools = deepcopy(tools)
    calls = [("reserve", "17"), ("find", "17"), ("reserve", "17")]
    observed = []

    def service(name, key):
        observed.append((name, key))
        return {"status": "timeout" if len(observed) == 1 else "ok", "key": key}

    results = asyncio.run(anthropic.dispatch(tools, calls, service))
    assert tools == original_tools
    assert observed == calls
    assert len(sent) == 4
    assert [row["status"] for row in results] == ["timeout", "ok", "ok"]
    for i, (name, key) in enumerate(calls):
        use = sent[-1]["messages"][2*i+1]["content"][0]
        result = sent[-1]["messages"][2*i+2]["content"][0]
        assert use["name"] == name and use["input"] == {"key": key}
        assert result["tool_use_id"] == use["id"]
        assert json.loads(result["content"]) == results[i]


def test_preflight_rejects_unsupported_tools_and_unknown_late_calls():
    def forbidden(*args):
        pytest.fail("An invalid mapping must fail before any simulated effect")

    tools = anthropic.example()
    bad_field = deepcopy(tools)
    bad_field[0]["input_schema"]["properties"]["key"]["type"] = "integer"
    for invalid in ([], bad_field, tools * 2, [dict(tools[0], type="web_search")]):
        with pytest.raises(ValueError):
            asyncio.run(anthropic.dispatch(invalid, [("lookup", "x")], forbidden))
    with pytest.raises(ValueError):
        asyncio.run(anthropic.dispatch(tools, [("lookup", "x"), ("other", "x")], forbidden))


def test_concurrent_dispatch_has_no_shared_history():
    async def run(key):
        return await anthropic.dispatch(anthropic.example(), [("lookup", key)],
                                        lambda name, value: {"key": value})

    async def both():
        return await asyncio.gather(run("a"), run("b"))

    assert asyncio.run(both()) == [[{"key": "a"}], [{"key": "b"}]]
