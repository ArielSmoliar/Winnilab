"""Actual SDK boundaries over the same local reservation service. No inference."""
import json
from typing import TypedDict

from agents import Agent, Model, ModelResponse, RunConfig, Runner, Usage, function_tool
from langgraph.graph import END, START, StateGraph
from mcp.server.fastmcp import FastMCP
from mcp.shared.memory import create_connected_server_and_client_session
from openai.types.responses import ResponseFunctionToolCall, ResponseOutputMessage, ResponseOutputText

from winnilab_lab.adapter import run_agent
from winnilab_lab.agent import root_agent
from winnilab_lab.services import Simulation


class Script(Model):
    """Issue another call only if the SDK returns a timeout to the model."""
    def __init__(self, sim):
        self.sim = sim

    async def get_response(self, system_instructions, input, *args, **kwargs):
        outputs = [] if isinstance(input, str) else [
            item for item in input if item.get("type") == "function_call_output"]
        value = json.loads(outputs[-1]["output"]) if outputs else None
        if not outputs or value["status"] == "timeout":
            n = len(outputs) + 1
            item = ResponseFunctionToolCall(
                call_id=f"reserve-{n}", name="reserve", type="function_call",
                arguments=json.dumps({"key": self.sim.key_for(n)}))
        else:
            item = ResponseOutputMessage(
                id="done", type="message", role="assistant", status="completed",
                content=[ResponseOutputText(type="output_text", text=json.dumps(value),
                                            annotations=[])])
        return ModelResponse(output=[item], usage=Usage(), response_id=None)

    def stream_response(self, *args, **kwargs):
        raise AssertionError("Streaming is outside the test contract")


async def openai(sim):
    @function_tool(failure_error_function=None)
    def reserve(key: str) -> str:
        """Reserve one place."""
        return json.dumps(sim.reserve(key))

    agent = Agent(name="Pip", model=Script(sim), tools=[reserve])
    result = await Runner.run(agent, "Reserve one place.", max_turns=3,
                              run_config=RunConfig(tracing_disabled=True))
    return json.loads(result.final_output)


class State(TypedDict):
    attempts: int
    result: dict


async def graph(sim):
    def invoke(state):
        n = state["attempts"] + 1
        return {"attempts": n, "result": sim.reserve(sim.key_for(n))}

    def route(state):
        return "reserve" if state["result"]["status"] == "timeout" else END

    flow = StateGraph(State)
    flow.add_node("reserve", invoke)
    flow.add_edge(START, "reserve")
    flow.add_conditional_edges("reserve", route)
    result = await flow.compile().ainvoke({"attempts": 0, "result": {}})
    return result["result"]


async def mcp(sim):
    server = FastMCP("Winnilab")

    @server.tool()
    def reserve(key: str) -> dict:
        """Reserve one place."""
        return sim.reserve(key)

    async with create_connected_server_and_client_session(server) as client:
        names = [tool.name for tool in (await client.list_tools()).tools]
        if names != ["reserve"]:
            raise ValueError("MCP discovery did not return the reservation tool")
        for n in (1, 2):
            result = await client.call_tool("reserve", {"key": sim.key_for(n)})
            if result.isError:
                raise ValueError("MCP failed to invoke reserve")
            value = result.structuredContent or json.loads(result.content[0].text)
            if value["status"] != "timeout":
                return value
    raise ValueError("Missing final MCP response")


RUNTIMES = ("google-adk", "openai-agents", "langgraph", "mcp")


async def exercise(runtime, service, fault, policy):
    if runtime == "google-adk":
        report = await run_agent(root_agent, service=service, fault=fault, policy=policy)
        result = report["exchanges"][-2]["result"]
    else:
        sim = Simulation(service, policy, fault)
        result = await {"openai-agents": openai, "langgraph": graph, "mcp": mcp}[runtime](sim)
        report = sim.report()
    return {
        "attempts": report["attempts"], "arrivals": report["calls"],
        "held": [r["id"] for r in report["ledger"]],
        "keys": [e["key"] for e in report["events"] if e["operation"] == "reserve.call"],
        "receipt": result["receipt"], "reply": result["status"],
        "saved": report["receipt"], "outcome": report["status"],
    }


def expected(service, fault, policy):
    """Independent business expectations, including each negative control."""
    ferry = service == "ferry"
    first = "2A" if ferry else "W-01"
    lost = fault == "after" and policy == "local"
    receipt = ("2B" if ferry else None) if lost else first
    keys = ["k-17"]
    if fault != "none":
        keys.append("k-17" if policy == "shared" else "k-28")
    return dict(attempts=len(keys), arrivals=2 if fault == "after" else 1,
                held=[first, "2B"] if lost and ferry else [first], keys=keys,
                receipt=receipt, saved=receipt, reply="confirmed" if receipt else "unavailable",
                outcome="fail" if lost else "pass")
