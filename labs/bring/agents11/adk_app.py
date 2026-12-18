"""Harbor ferry app using Google ADK and an offline function-calling model."""
import asyncio
import json

from google.adk.agents import Agent
from google.adk.agents.run_config import RunConfig
from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_response import LlmResponse
from google.adk.runners import InMemoryRunner
from google.genai import types

from . import booking

TOOLS = ["lookup", "reserve"]


class LocalModel(BaseLlm):
    async def generate_content_async(self, llm_request, stream=False):
        # One requested operation per turn. Only the application decides to retry.
        part = llm_request.contents[-1].parts[0]
        if part.function_response is None:
            request = json.loads(part.text)
            reply = types.Part(function_call=types.FunctionCall(**request))
        else:
            reply = types.Part(text="Done")
        yield LlmResponse(content=types.Content(role="model", parts=[reply]))


async def _run(url, policy):
    tools = booking.tools(url)
    agent = Agent(name="ferry", model=LocalModel(model="offline"),
                  tools=[tools[name] for name in TOOLS])
    runner = InMemoryRunner(agent=agent, app_name="harbor")
    try:
        session = await runner.session_service.create_session(app_name="harbor", user_id="guest")

        async def invoke(name, args):
            prompt = json.dumps({"name": name, "args": args})
            message = types.Content(role="user", parts=[types.Part(text=prompt)])
            replies = []
            async for event in runner.run_async(
                user_id=session.user_id, session_id=session.id, new_message=message,
                run_config=RunConfig(max_llm_calls=2),
            ):
                if event.error_code:
                    raise RuntimeError("ADK run failed")
                replies.extend(event.get_function_responses())
            response, = replies
            return response.response

        return await booking.process(policy, invoke)
    finally:
        await runner.close()


def run(url, policy):
    return asyncio.run(_run(url, policy))
