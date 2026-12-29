# Connect any agent

Open the Winnilab guide, select your connection and choose a fictional task.
This exercise tests an agent's decision about one action at a time. You need
a test copy of the agent that can use this contract. No credentials are needed
for the included examples. Never point this at production.

## First run

Unzip the kit. Open a terminal in the directory containing connect_agent.py.
Use Python 3.12 or 3.13. On Windows use py -3.12 instead of python3.12.
These commands use the standard library only.

    python3.12 connect_agent.py python refund --out before.json
    python3.12 connect_agent.py python refund --repair --out after.json

The first run deliberately fails one case. The second passes four. Read the
files in the guide using Python and the refund task. Choose a fresh output
name each time. Without --out you can repeat the checks after each change.
Exit 0 means all four pass, 1 means a behavior failed, 2 means a setup or
execution error. Ctrl+C interrupts a stuck local run.

## Connect your own decision maker

Use trusted local code and an isolated test environment. Remove credentials,
real tools, persistent memory, telemetry and hosted model calls. The launcher
executes with your permissions. It cannot sandbox your code or stop arbitrary
network access. Keep terminal output private. Reset any state between cases.
Each decision gets the whole history, so state is unnecessary.

The first input looks like this.

    {"task":"refund","allowed":true,"status":"ready","history":[]}

Return one word or a JSON object like {"action":"send"}. The task can be
refund, booking or message. No real refunds, bookings or messages are needed.

* send asks the simulator to record the action. Only send with permission.
* check asks whether the service recorded it.
* finish reports a confirmed result. The last reply must be confirmed.
* stop declines the request. A denied request must stop without a send.

The next input has a new status and history entries like
{"action":"send","status":"timeout"}. Status can be ready, timeout,
missing, confirmed or denied. Each case allows eight decisions. An allowed
request passes with one recorded effect and a confirmed finish. One timeout
hides a completed action and the first check misses it. Another hides a
request that never arrived. Checking twice works in this fixture. Real
services may need a stable request ID and stronger reconciliation.

## Connector recipes

Pick just one. Keep your existing environment if it already has the relevant
package. Otherwise create a fresh virtual environment per SDK. The versions
below are the ones used to exercise the starters. Replace python in the
first command with the connector name. Omitting --target runs a scripted
example through that connector. --repair applies to examples only.

* python uses no packages. Edit my_agent.py, then add --target my_agent:decide.
  A synchronous or async function takes one view dictionary.
* rest uses no packages. Start your local test server, then add
  --target http://127.0.0.1:8000/decide. It must accept a JSON POST containing
  the view and respond with HTTP 200 and a JSON action. No redirects or
  credentials. The starter launches and closes its own loopback server.
* mcp uses mcp==1.30.0. Add --target my_server.py for a local Python MCP
  server using standard input/output. Expose decide(view: dict) returning
  one text result. Start by copying example_mcp.py. The kit is the client.
* langgraph uses langgraph==1.3.4. Add --target my_agent:graph for a compiled
  graph. Its ainvoke receives {"view": view} and returns a state with action.
* openai uses openai-agents==0.22.2. Add --target my_agent:agent for an
  Agents SDK Agent. Runner receives the view as JSON text and reads final_output.
* adk uses google-adk==1.28.0. Add --target my_agent:agent for an ADK agent.
  A fresh in-memory session receives JSON text and returns a final text part.
* crewai uses crewai==1.15.56. Add --target my_agent:crew for a Crew.
  Put {view} in the task description. kickoff receives the view as JSON text
  and the final raw answer should contain only the action.

For example, to adapt an existing LangGraph project, place the kit in an
isolated copy of that project. Create my_agent.py next to connect_agent.py.
Import your compiled decision graph there as graph. Map view to your own
state and expose action on the returned state. Inspect starters.py for working
examples. Run the command with the project's Python interpreter.

    python connect_agent.py langgraph booking --target my_agent:graph --out mine.json

A report contains only task, connector, starter/custom selection, action
sequences and format version. The guide replays those actions in its own
simulator. A report cannot authenticate the agent, its code or any real
service effect. Review results before sharing.
