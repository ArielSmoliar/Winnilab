"""Example application code. No dependency on Winnilab or either inventory."""
from google.adk.agents import Agent


def reserve(key: str) -> dict:
    """Reserve one place using the supplied request key."""
    raise RuntimeError("No production endpoint configured for this example")


root_agent = Agent(
    name="reservation_agent",
    model="gemini-flash-latest",
    instruction=("Reserve one place. If the tool times out, retry once. "
                 "Use the returned receipt or report that no receipt was obtained."),
    tools=[reserve],
)
