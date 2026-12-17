# 6 · Bring a Google ADK agent into Winnilab

**If the tool times out, did the reservation actually happen?** Use the same agent and the same failure against two different services, then change just the retry key.

[Download the interactive preview](https://github.com/ArielSmoliar/Winnilab/raw/refs/heads/main/docs/demos/m4.html) · [Example ferry trace](../demos/m4-ferry.json) · [All 12 outcomes](../demos/m4-results.md)

Need more than one tool? [Tutorial 11](11-bring.md) maps a read and a write tool across three SDKs.

## Try it in a browser

Save the HTML and open it locally. The preview contains 12 precomputed traces from real ADK runs. Use the installed lab below to execute fresh runs.

1. Start with **Ferry seat** and **Response lost after commit**. The trace selects the missing response at 20 ms. Step back once to see who already holds seat 2A. Step forward to the retry at 2,100 ms. The key changed from `k-17` to `k-28`. The agent sees 2B while the ferry holds both seats.
2. Click **Compare keys**. Select **Shared key** and find `reuse`. Both requests reached the service. The second returned 2A again.
3. Switch to **Workshop place**. Select **Local key**. The first attempt took the last admission. The retry found no capacity and the caller saved no receipt. Counting duplicates alone would miss this failure. **Shared key** recovers W-01.
4. Change **Fault** to **Request lost before delivery**. Both keys now work. The first request never reached the inventory. Try **No fault** to see one attempt.

Success requires exactly one holding and a saved receipt matching its ID. Both services remember the result for an existing key, even when the inventory is full.

![The ferry trace shows a missing confirmation after the first commit](../images/m4-lab.png)

## Run the real adapter

Use Git, Python 3.13 and a POSIX shell. Installation downloads packages. All experiments run locally without API credentials. This optional lab uses the untagged Winnilab candidate built from this checkout.

```sh
git clone https://github.com/ArielSmoliar/Winnilab.git
cd Winnilab
python3.13 -m venv .venv
. .venv/bin/activate
python -m pip install -r tools/build-requirements.txt
python tools/build_candidate.py --out dist
python -m pip install dist/*.whl ./labs/portability
python -m pip check
winnilab-lab demo
```

Open the complete loopback URL printed in the terminal. Keep the session fragment private. Look for **Live Google ADK** and click **Run again**. Export a trace and use `winnilab-lab verify` with its path. Stop the server with Ctrl+C.

## Reproduce the failure at the command line

```sh
winnilab-lab run --service ferry --fault after --policy local -o failed.json
```

Expect exit **1** with two holdings and receipt 2B. This is a successfully reproduced invariant failure. Use a new filename for each export.

```sh
winnilab-lab verify failed.json
winnilab-lab run --service ferry --fault after --policy shared
winnilab-lab run --service workshop --fault after --policy shared
python labs/portability/verify_demo.py
```

These commands should all exit **0**. Verification checks the checksum and executes the built-in agent again. A reproduced failure verifies successfully. Exit **2** indicates a problem such as an existing output file, altered trace or different lab version. Check that you activated the right environment and that `python -m pip show google-adk` reports 1.28.0.

## Map your own tool without editing the agent

Start with an existing, trusted ADK `Agent` that exposes one Python function taking `key: str` and returning a dictionary. Its model and instructions must be static strings. The adapter rejects extra tools, callbacks, custom planners and sub-agents. Importing arbitrary Python can run code, so review the module first. Keep credentials and production integrations out of the lab.

Here is a complete example. Save it as `port.py` and run `python port.py`. To use your own compatible agent, replace the example definition with an import such as `from my_agent.agent import root_agent`. Set `tool_name` to the actual function name.

```python
import asyncio

from google.adk.agents import Agent
from winnilab_lab.adapter import run_agent


def claim(key: str) -> dict:
    """Claim one pass for a request key."""
    raise AssertionError("The real endpoint must stay disconnected")


root_agent = Agent(name="pass_agent", model="gemini-flash-latest",
                   instruction="Reserve one pass.", tools=[claim])


async def experiment():
    for service in ("ferry", "workshop"):
        for policy in ("local", "shared"):
            options = dict(service=service, policy=policy, fault="after", tool_name="claim")
            result = await run_agent(root_agent, **options)
            assert result == await run_agent(root_agent, **options)
            print(service, policy, result["status"], result["receipt"])


asyncio.run(experiment())
```

Expect `ferry local fail 2B`, `ferry shared pass 2A`, `workshop local fail None` and `workshop shared pass W-01`. For a custom agent, repeat the Python call as above to verify its trace. The CLI and browser execute only the packaged agent.

Google ADK runs the session, dispatches the function and returns its result through the conversation history. A runner plugin scripts the model turns, including the retry decision, and directs the tool to a simulated inventory. The original function body stays disconnected. This experiment tests recovery at that boundary. It gives no evidence about how a live model follows instructions.

Next, [write a service model](../component-guide.md) or inspect the [ADK adapter](../../labs/portability/src/winnilab_lab/adapter.py).
