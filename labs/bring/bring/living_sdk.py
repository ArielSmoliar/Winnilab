"""Offline decision tools. Each SDK sees the same limited observation as a policy."""
import asyncio
import json


def cautious(view):
    """Recheck travel, ask about other purchases and avoid repeating a receipt."""
    if view["receipt"]:
        return "skip"
    return "verify" if view["travel"] else "ask"


def connect(sdk, decide=cautious):
    """Return a synchronous world policy. Only trusted local Python belongs here."""
    if sdk == "adk":
        from google.adk.agents import Agent
        from .adk import dispatch

        def choose(key: str) -> dict:
            """Choose an action for a JSON observation."""
            raise AssertionError("Must use the local tool binding")

        agent = Agent(name="planner", model="offline", tools=[choose])
    elif sdk == "openai":
        from agents import Agent, function_tool
        from .openai import dispatch

        @function_tool
        def choose(key: str) -> dict:
            """Choose an action for a JSON observation."""
            raise AssertionError("Must use the local tool binding")

        agent = Agent(name="planner", tools=[choose])
    else:
        raise ValueError("Choose adk or openai")

    def invoke(name, key):
        return {"action": decide(json.loads(key))}

    def policy(view):
        calls = [("choose", json.dumps(view, allow_nan=False))]
        response, = asyncio.run(dispatch(agent, calls, invoke))
        return response["action"]

    return policy
