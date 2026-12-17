"""Anthropic Messages adapter with scripted responses and a local tool boundary."""

import json
import re

import httpx2
from anthropic import AsyncAnthropic

from ._script import Script


def example():
    """An existing Messages tools list can be passed in place of this example."""
    return [
        {
            "name": name,
            "description": description,
            "input_schema": {
                "type": "object",
                "properties": {"key": {"type": "string"}},
                "required": ["key"],
                "additionalProperties": False,
            },
        }
        for name, description in (
            ("lookup", "Check availability for this request key."),
            ("reserve", "Reserve one place under this request key."),
        )
    ]


def _tool_names(tools):
    if not isinstance(tools, list) or not tools:
        raise ValueError("Pass a nonempty list of Anthropic client tool definitions")
    names = set()
    for tool in tools:
        if (not isinstance(tool, dict) or tool.get("type", "custom") != "custom"
                or set(tool) - {"name", "description", "input_schema", "type"}):
            raise ValueError("Only named client tools with a simple input_schema are supported")
        name = tool.get("name")
        schema = tool.get("input_schema")
        if (not isinstance(name, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", name)
                or name in names or not isinstance(tool.get("description", ""), str)):
            raise ValueError("Tool names must be valid and unique, and descriptions must be strings")
        if (not isinstance(schema, dict) or schema.get("type") != "object"
                or set(schema) - {"type", "properties", "required", "additionalProperties"}
                or schema.get("required") != ["key"]
                or not isinstance(schema.get("additionalProperties", False), bool)):
            raise ValueError("Expected an object with one required field, key")
        props = schema.get("properties")
        if (not isinstance(props, dict) or set(props) != {"key"}
                or not isinstance(props["key"], dict) or props["key"].get("type") != "string"
                or set(props["key"]) - {"type", "description"}
                or not isinstance(props["key"].get("description", ""), str)):
            raise ValueError("Expected a single string property named key")
        names.add(name)
    return names


async def dispatch(agent, calls, invoke):
    """Round-trip each scripted tool use and its simulated result through Messages."""
    script = Script(_tool_names(agent), calls, invoke)
    messages = [{"role": "user", "content": "Process the reservation."}]
    observed = []

    async def respond(request):
        # Decode what the SDK actually sent. Only a matching tool result advances
        # the script, including the final result after the last tool call.
        body = json.loads(request.content)
        if body["tools"] != agent or len(body["messages"]) != 1 + 2 * turn:
            raise ValueError("Messages request does not match the tool script")
        if turn:
            use, result = body["messages"][-2:]
            block = result["content"][0]
            if (block["type"] != "tool_result"
                    or block["tool_use_id"] != use["content"][0]["id"]):
                raise ValueError("Tool result does not match the previous tool use")
            observed.append(json.loads(block["content"]))
        index = len(observed)
        if index == len(script.calls):
            content = {"type": "text", "text": "Done"}
            reason = "end_turn"
        else:
            name, key = script.calls[index]
            content = {"type": "tool_use", "id": f"toolu_{index}", "name": name,
                       "input": {"key": key}}
            reason = "tool_use"
        return httpx2.Response(200, json={
            "id": f"msg_{index}", "type": "message", "role": "assistant",
            "model": body["model"], "content": [content], "stop_reason": reason,
            "stop_sequence": None, "usage": {"input_tokens": 0, "output_tokens": 0},
        })

    http = httpx2.AsyncClient(transport=httpx2.MockTransport(respond), trust_env=False)
    async with AsyncAnthropic(api_key="offline", base_url="https://offline.invalid",
                              http_client=http, max_retries=0, open_telemetry=False) as client:
        for turn in range(len(script.calls) + 1):
            reply = await client.messages.create(
                model="offline-script", messages=messages, tools=agent, max_tokens=128,
            )
            if turn == len(script.calls):
                if reply.stop_reason != "end_turn" or len(observed) != len(script.calls):
                    raise ValueError("Script did not complete")
                return script.verify(observed)
            tool, = reply.content
            name, key = script.calls[turn]
            if (reply.stop_reason != "tool_use" or tool.type != "tool_use"
                    or tool.name != name or tool.input != {"key": key}):
                raise ValueError("Unexpected tool use")
            output = script.call(tool.name, tool.input["key"])
            messages.append({"role": "assistant", "content": reply.content})
            messages.append({"role": "user", "content": [{
                "type": "tool_result", "tool_use_id": tool.id,
                "content": json.dumps(output, allow_nan=False),
            }]})
