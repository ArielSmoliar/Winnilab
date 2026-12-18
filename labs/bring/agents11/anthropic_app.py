"""Harbor ferry app using Anthropic Messages with an offline transport."""
import asyncio
import json

from anthropic import AsyncAnthropic
import httpx2

from . import booking

TOOLS = ["lookup", "reserve"]
SCHEMA = {
    "type": "object",
    "properties": {"key": {"type": "string"}, "trip": {"type": "string"},
                   "seats": {"type": "integer"}},
    "required": ["key", "trip", "seats"],
    "additionalProperties": False,
}


async def respond(request):
    """The mock provider requests one tool, then echoes its serialized reply."""
    body = json.loads(request.content)
    messages = body["messages"]
    if len(messages) == 1:
        order = json.loads(messages[0]["content"])
        block = {"type": "tool_use", "id": "toolu_1", "name": order["name"],
                 "input": order["args"]}
        reason = "tool_use"
    else:
        result, = messages[-1]["content"]
        if result["tool_use_id"] != messages[-2]["content"][0]["id"]:
            raise ValueError("Tool result has the wrong ID")
        block = {"type": "text", "text": result["content"]}
        reason = "end_turn"
    return httpx2.Response(200, json={
        "id": "msg_1", "type": "message", "role": "assistant",
        "model": body["model"], "content": [block], "stop_reason": reason,
        "stop_sequence": None, "usage": {"input_tokens": 0, "output_tokens": 0},
    })


async def _run(url, policy):
    tools = booking.tools(url)
    specs = [{"name": name, "input_schema": SCHEMA} for name in TOOLS]
    http = httpx2.AsyncClient(transport=httpx2.MockTransport(respond), trust_env=False)
    async with AsyncAnthropic(api_key="offline", base_url="https://offline.invalid",
                              http_client=http, max_retries=0, open_telemetry=False) as client:
        async def invoke(name, args):
            prompt = json.dumps({"name": name, "args": args})
            messages = [{"role": "user", "content": prompt}]
            reply = await client.messages.create(
                model="offline", messages=messages, tools=specs, max_tokens=128,
            )
            tool, = reply.content
            output = tools[tool.name](**tool.input)
            messages.append({"role": "assistant", "content": reply.content})
            messages.append({"role": "user", "content": [{
                "type": "tool_result", "tool_use_id": tool.id, "content": json.dumps(output),
            }]})
            done = await client.messages.create(
                model="offline", messages=messages, tools=specs, max_tokens=128,
            )
            return json.loads(done.content[0].text)

        return await booking.process(policy, invoke)


def run(url, policy):
    return asyncio.run(_run(url, policy))
