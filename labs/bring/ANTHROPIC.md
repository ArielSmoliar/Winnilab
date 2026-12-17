# Test an Anthropic Messages tool contract

A confirmation gets lost after a ferry books a seat. Does the retry hold a second seat? This test sends your tool definitions through the Anthropic Python SDK and compares the receipt with the simulated service ledger.

Use Python 3.13 in a fresh environment. From the repository root, install the lab and its Anthropic extra.

```sh
python -m pip install . './labs/bring[anthropic]'
```

Save this example as a Python script and run it in that environment.

```python
import asyncio
from bring import anthropic
from bring.experiment import run_sdk


async def compare():
    tools = anthropic.example()
    names = ("lookup", "reserve")
    for policy in ("baseline", "candidate"):
        report = await run_sdk(anthropic, tools, "Lost confirmation", policy, tools=names)
        print(policy, report["summary"], report["checks"])


asyncio.run(compare())
```

Expect two bookings and receipt 2B for the baseline. The candidate reuses the original key, so it holds one seat and returns receipt 2A.

## Use your own tools

Replace `anthropic.example()` with the list of client tool definitions you pass as `tools` to `messages.create`. Set `names` to your read and write tool names, in that order. Each definition needs a unique name and a simple object schema with one required string property called `key`. Keep the optional description or `type="custom"`. Leave out server tools, schema constraints and other fields. The adapter checks the mappings before the first service action.

The real SDK serializes the tool schemas, decodes scripted `tool_use` blocks and submits the matching `tool_result` messages. An in-memory transport reads each result and verifies the call ID. The local simulator handles the service effects. No credentials are needed. This exercises the Messages interface under scripted decisions. It does not evaluate Claude, run a hosted agent, or execute your production tools.
