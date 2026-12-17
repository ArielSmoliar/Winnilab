"""Exercise a plain multi-tool Google ADK Agent with a scripted local model."""
from inspect import Parameter, isfunction, signature

from google.adk.agents import Agent
from google.adk.agents.run_config import RunConfig
from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_response import LlmResponse
from google.adk.runners import InMemoryRunner
from google.genai import types

from ._script import Script


class _Model(BaseLlm):
    calls: list[tuple[str, str]]
    turn: int = 0

    async def generate_content_async(self, llm_request, stream=False):
        if self.turn == len(self.calls):
            part = types.Part(text="Done")
        else:
            name, key = self.calls[self.turn]
            self.turn += 1
            part = types.Part(function_call=types.FunctionCall(name=name, args={"key": key}))
        yield LlmResponse(content=types.Content(role="model", parts=[part]))


def _name(tool):
    if not isfunction(tool):
        raise ValueError("Expected plain ADK function tools")
    params = signature(tool).parameters
    key = params.get("key")
    if (len(params) != 1 or key is None or key.default is not Parameter.empty
            or key.annotation not in (str, "str")
            or key.kind not in (Parameter.POSITIONAL_OR_KEYWORD, Parameter.KEYWORD_ONLY)):
        raise ValueError("Expected a single required key: str")
    return tool.__name__


def _bind(name, script):
    def simulated(key: str) -> dict:
        return script.call(name, key)

    simulated.__name__ = name
    return simulated


async def dispatch(agent, calls, invoke):
    """Run mapped tools in a fresh ADK session without invoking originals."""
    defaults = Agent(name="defaults")
    allowed = {"name", "description", "model", "instruction", "tools"}
    if (type(agent) is not Agent or not isinstance(agent.instruction, str)
            or not isinstance(agent.model, str)
            or any(getattr(agent, k) != getattr(defaults, k)
                   for k in Agent.model_fields if k not in allowed)):
        raise ValueError("Expected plain ADK Agent with static instructions and no callbacks")
    names = [_name(t) for t in agent.tools]
    script = Script(names, calls, invoke)
    local = agent.model_copy(update={
        "model": _Model(model="winnilab", calls=script.calls),
        "tools": [_bind(name, script) for name in names],
    })
    runner = InMemoryRunner(agent=local, app_name="bring")
    observed = []
    try:
        session = await runner.session_service.create_session(app_name="bring", user_id="tester")
        prompt = types.Content(role="user", parts=[types.Part(text="Run the case.")])
        async for event in runner.run_async(
            user_id=session.user_id, session_id=session.id, new_message=prompt,
            run_config=RunConfig(max_llm_calls=len(script.calls) + 1),
        ):
            if event.error_code:
                raise RuntimeError("ADK run failed")
            observed.extend(response.response for response in event.get_function_responses())
    finally:
        await runner.close()
    return script.verify(observed)


def example():
    def lookup(key: str) -> dict:
        """Look up a request."""
        raise AssertionError("Live lookup must stay disconnected")

    def reserve(key: str) -> dict:
        """Reserve one place."""
        raise AssertionError("Live reservation must stay disconnected")

    return Agent(name="reservation_agent", model="gemini-flash-latest",
                 instruction="Look up and reserve a place.", tools=[lookup, reserve])
