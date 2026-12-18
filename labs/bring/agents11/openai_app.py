"""Harbor ferry app using the OpenAI Agents SDK and an offline model."""
import asyncio
import json

from agents import Agent, Model, ModelResponse, RunConfig, Runner, Usage, function_tool
from openai.types.responses import ResponseFunctionToolCall, ResponseOutputMessage, ResponseOutputText

from . import booking

TOOLS = ["reserve", "lookup"]


class LocalModel(Model):
    async def get_response(self, system_instructions, input, *args, **kwargs):
        if isinstance(input, str) or input[-1].get("role") == "user":
            request = json.loads(input if isinstance(input, str) else input[-1]["content"])
            item = ResponseFunctionToolCall(
                call_id="call-1", name=request["name"], type="function_call",
                arguments=json.dumps(request["args"]),
            )
        else:
            result, = [i["output"] for i in input if i.get("type") == "function_call_output"]
            item = ResponseOutputMessage(
                id="done", type="message", role="assistant", status="completed",
                content=[ResponseOutputText(type="output_text", text=result, annotations=[])],
            )
        return ModelResponse(output=[item], usage=Usage(), response_id=None)

    def stream_response(self, *args, **kwargs):
        raise RuntimeError("Streaming is unsupported")


def as_tool(name, operation):
    @function_tool(name_override=name, failure_error_function=None)
    def service(key: str, trip: str, seats: int) -> str:
        return json.dumps(operation(key, trip, seats))
    return service


async def _run(url, policy):
    tools = booking.tools(url)
    agent = Agent(name="ferry", model=LocalModel(),
                  tools=[as_tool(name, tools[name]) for name in TOOLS])

    async def invoke(name, args):
        prompt = json.dumps({"name": name, "args": args})
        result = await Runner.run(agent, prompt, max_turns=2,
                                  run_config=RunConfig(tracing_disabled=True))
        return json.loads(result.final_output)

    return await booking.process(policy, invoke)


def run(url, policy):
    return asyncio.run(_run(url, policy))
