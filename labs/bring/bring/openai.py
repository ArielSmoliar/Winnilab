"""Exercise an OpenAI Agents SDK Agent with local model and function tools."""
import json

from agents import Agent, FunctionTool, Model, ModelResponse, RunConfig, Runner, Usage, function_tool
from openai.types.responses import ResponseFunctionToolCall, ResponseOutputMessage, ResponseOutputText

from ._script import Script


class _Model(Model):
    def __init__(self, calls):
        self.calls = calls

    async def get_response(self, system_instructions, input, *args, **kwargs):
        outputs = [] if isinstance(input, str) else [
            item["output"] for item in input if item.get("type") == "function_call_output"]
        n = len(outputs)
        if n == len(self.calls):
            text = json.dumps([json.loads(output) for output in outputs])
            item = ResponseOutputMessage(
                id="done", type="message", role="assistant", status="completed",
                content=[ResponseOutputText(type="output_text", text=text, annotations=[])])
        else:
            name, key = self.calls[n]
            item = ResponseFunctionToolCall(
                call_id=f"call-{n}", name=name, type="function_call",
                arguments=json.dumps({"key": key}))
        return ModelResponse(output=[item], usage=Usage(), response_id=None)

    def stream_response(self, *args, **kwargs):
        raise RuntimeError("Streaming is unsupported")


def _name(tool):
    if (type(tool) is not FunctionTool or tool.is_enabled is not True
            or tool.needs_approval is not False or tool.tool_input_guardrails
            or tool.tool_output_guardrails or tool.defer_loading or tool.custom_data_extractor
            or tool.timeout_seconds is not None or tool.output_json_schema is not None
            or tool.allowed_callers):
        raise ValueError("Expected plain OpenAI function tools without hooks or approval")
    schema = tool.params_json_schema
    props = schema.get("properties", {})
    if (schema.get("type") != "object" or schema.get("required") != ["key"]
            or set(schema) - {"type", "title", "description", "properties", "required",
                              "additionalProperties"}
            or schema.get("additionalProperties", False) is not False
            or set(props) != {"key"} or props["key"].get("type") != "string"
            or set(props["key"]) - {"type", "title", "description"}):
        raise ValueError("Expected a single required key: str")
    return tool.name


def _bind(name, script):
    @function_tool(name_override=name, failure_error_function=None)
    def simulated(key: str) -> str:
        return json.dumps(script.call(name, key))

    return simulated


async def dispatch(agent, calls, invoke):
    """Dispatch only local replacements and inspect SDK-observed tool results."""
    if (type(agent) is not Agent or agent.hooks is not None or agent.handoffs or agent.mcp_servers
            or agent.input_guardrails or agent.output_guardrails or agent.prompt is not None
            or agent.output_type is not None or agent.tool_use_behavior != "run_llm_again"
            or not isinstance(agent.instructions, (str, type(None)))):
        raise ValueError("Expected plain OpenAI Agent with static instructions and no hooks")
    names = [_name(tool) for tool in agent.tools]
    script = Script(names, calls, invoke)
    local = agent.clone(model=_Model(script.calls), tools=[_bind(n, script) for n in names])
    result = await Runner.run(local, "Run the case.", max_turns=len(script.calls) + 1,
                              run_config=RunConfig(tracing_disabled=True))
    return script.verify(json.loads(result.final_output))


def example():
    @function_tool
    def lookup(key: str) -> dict:
        """Look up a request."""
        raise AssertionError("Live lookup must stay disconnected")

    @function_tool
    def reserve(key: str) -> dict:
        """Reserve one place."""
        raise AssertionError("Live reservation must stay disconnected")

    return Agent(name="reservation_agent", instructions="Look up and reserve a place.",
                 tools=[lookup, reserve])
