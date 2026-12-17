"""ADK runner plugin for a bounded, deterministic reservation scenario."""
from hashlib import sha256
from importlib.metadata import version
from inspect import Parameter, isfunction, signature
import asyncio

from google.adk.agents import Agent
from google.adk.agents.run_config import RunConfig
from google.adk.apps import App
from google.adk.models.llm_response import LlmResponse
from google.adk.plugins.base_plugin import BasePlugin
from google.adk.runners import InMemoryRunner
from google.genai import types

from winnilab import bundle
from .agent import root_agent
from .services import Simulation


def _digest(data):
    return sha256(bundle.canonical(data)).hexdigest()


def _profile(agent, tool_name):
    # This is a compatibility check for trusted local code, not a sandbox.
    allowed = {"name", "description", "instruction", "model", "tools"}
    defaults = Agent(name="defaults")
    if (type(agent) is not Agent or len(agent.tools) != 1
            or not isinstance(agent.instruction, str) or not isinstance(agent.model, str)
            or any(getattr(agent, field) != getattr(defaults, field)
                   for field in Agent.model_fields if field not in allowed)):
        raise ValueError("Use a plain ADK Agent with one function, static instructions and no callbacks")
    tool = agent.tools[0]
    if not isfunction(tool) or tool.__name__ != tool_name:
        raise ValueError("Map exactly one named function accepting key")
    contract = signature(tool)
    key = contract.parameters.get("key")
    if (len(contract.parameters) != 1 or key is None
            or key.kind not in (Parameter.POSITIONAL_OR_KEYWORD, Parameter.KEYWORD_ONLY)
            or key.annotation not in (str, "str") or key.default is not Parameter.empty
            or contract.return_annotation not in (dict, "dict", Parameter.empty)):
        raise ValueError("Expected a reservation function with signature (key: str) -> dict")
    return _digest({"agent": agent.name, "model": agent.model, "instruction": agent.instruction,
                    "description": agent.description, "tool": tool_name, "signature": str(contract)})


class ReservationAdapter(BasePlugin):
    """Override model turns and tool execution at the runner boundary."""

    def __init__(self, simulation, tool_name):
        super().__init__(name="winnilab_reservations")
        self.simulation = simulation
        self.tool_name = tool_name
        self.turns = 0
        self.pending = None
        self.results = []

    async def before_model_callback(self, *, callback_context, llm_request):
        self.turns += 1
        if self.pending or self.turns > 3:
            raise RuntimeError("Unexpected ADK model turn")
        if self.results:
            # Only retry if the actual ADK history delivered a timeout.
            replies = [part.function_response for part in llm_request.contents[-1].parts
                       if part.function_response]
            if (len(replies) != 1 or replies[0].name != self.tool_name
                    or replies[0].response != self.results[-1]):
                raise RuntimeError("Missing or inconsistent ADK tool response")
            reply = replies[0].response
            if reply["status"] != "timeout" or len(self.results) == 2:
                text = reply["receipt"] or "No receipt"
                return LlmResponse(content=types.Content(role="model", parts=[types.Part(text=text)]))
        self.pending = self.simulation.key_for(self.turns)
        call = types.FunctionCall(name=self.tool_name, args={"key": self.pending})
        return LlmResponse(content=types.Content(role="model", parts=[types.Part(function_call=call)]))

    async def before_tool_callback(self, *, tool, tool_args, tool_context):
        if (self.pending is None or tool.name != self.tool_name
                or tool_args != {"key": self.pending}):
            raise RuntimeError("Unmapped ADK dispatch")
        self.pending = None
        result = self.simulation.reserve(tool_args["key"])
        self.results.append(result)
        return result


async def run_agent(agent, *, service, policy, fault, tool_name="reserve"):
    """Bind a trusted ADK agent to a fresh service, session and virtual clock."""
    simulation = Simulation(service, policy, fault)
    fingerprint = _profile(agent, tool_name)
    adapter = ReservationAdapter(simulation, tool_name)
    app = App(name="winnilab_lab", root_agent=agent, plugins=[adapter])
    runner = InMemoryRunner(app=app)
    events = []
    try:
        session = await runner.session_service.create_session(app_name=app.name, user_id="fictional")
        prompt = types.Content(role="user", parts=[types.Part(text="Reserve one place.")])
        async for event in runner.run_async(user_id=session.user_id, session_id=session.id,
                                             new_message=prompt, run_config=RunConfig(max_llm_calls=3)):
            if event.error_code:
                raise RuntimeError("ADK reported an execution error")
            for call in event.get_function_calls():
                events.append({"type": "call", "name": call.name, "arguments": call.args})
            for response in event.get_function_responses():
                events.append({"type": "response", "name": response.name, "result": response.response})
            if event.is_final_response():
                events.append({"type": "final"})
    finally:
        await runner.close()

    report = simulation.report()
    if ([item["type"] for item in events] != ["call", "response"] * report["attempts"] + ["final"]
            or not adapter.results or report["attempts"] != len(adapter.results)):
        raise RuntimeError("Incomplete ADK tool exchange")
    report.update(version=1, agent=agent.name, agent_digest=fingerprint, tool=tool_name,
                  adapter="before_tool_callback", model="scripted", framework="Google ADK",
                  framework_version=version("google-adk"), adk_events=len(events), exchanges=events)
    return {**report, "digest": _digest(report)}


def execute(*, service, policy, fault):
    return asyncio.run(run_agent(root_agent, service=service, policy=policy, fault=fault))
