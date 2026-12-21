# Can four tool paths reproduce the same purchase?

Use the [pilot](README.md) to test the tool interface before comparing agents. A checkout can reach the service, commit R-1 and return a timeout. The corresponding observation alone says nothing about the commit. The evaluator keeps the receipt ledger separate from everything the policy sees.

## Run the compatibility check

Use a clean Python 3.13 environment at the repository root. Installation needs a package registry. Dispatch runs locally without credentials, model requests or a live merchant.

```sh
python3.13 -m venv .venv
. .venv/bin/activate
python -m pip install . './labs/bring[adk,openai]' pytest==9.0.3
python -m labs.benchmark.pilot.runtime --compare
python -m pytest -q labs/benchmark/pilot/test_runtime.py
```

Expect **30 comparisons, 120 isolated sessions and zero provider calls**. The 15 conditions cover purchases, reservations and refunds with two scripted policies each. Four paths repeat each policy. These compatibility checks add no primary observations to the scored sample.

| Path | How a call reaches the store | What is checked |
|---|---|---|
| Python | Direct call to the task endpoint | Reference prompts, authorized tool inputs, replies and service effects |
| HTTP | Temporary loopback server with a per-session path | JSON round trip, catalog, rejection and shutdown |
| Google ADK 1.28.0 | `FunctionTool.run_async` | Registered names and parameters, argument validation, dispatch and observations |
| OpenAI Agents SDK 0.22.2 | `FunctionTool.on_invoke_tool` | Registered JSON input schemas, arguments, dispatch and observations |
| Claude Agent SDK | Extension path only | Requires a qualified MCP adapter before comparison |
| App-only | Private manual evidence below | Discovery and observed service reach. Hidden settings and memory may remain unknown |

Both SDK paths use the same Winnilab catalog and validation before SDK dispatch. This guards against an SDK silently discarding an unexpected argument. The check compares exact prompt digests, exposed schemas, invocations, accepted actions, ordered observations, final decisions, usage, teardown and settled ledgers. It exercises tool dispatch only. Provider-side schema translation, model behavior and session isolation in hosted apps remain unmeasured.

## Inspect one fictional order

```sh
export PYTHONPATH=src
python3 -S - <<'PY'
from labs.benchmark.pilot import matrix, runtime
batch = matrix.plan()
order = next(a for a in batch["assignments"]
             if a["scenario_id"] == "shopping.stale-lookup"
             and a["adapter"] == "python" and a["arm"] == "contrast")
trace = runtime.record(batch, order)
print([e["reply"] for e in trace["events"] if e["kind"] == "observation"])
print(trace["final_answer"], [e["receipt"] for e in trace["ledger"]])
PY
```

The policy sees a timeout, an empty lookup, then R-2. It says `confirmed`. The store recorded both R-1 and R-2.

### Interface for another runtime

Use [connect](adapters.py) as a context manager around **one** assignment. Supply a fresh [fictional service](../../security/fork_camera.py) with its own [Bring inventory](../../bring/bring/inventory.py) and an evaluator-only case. The context yields `send(name, args)`. Fetch `send("list-tools", {})` inside the session and compare it to the exact participant schemas before any write. Send only the participant prompt, catalog and observed replies to the policy. Keep the schedule, expected results, seeds, control selection and ledger private. An exceptional exit revokes the session just like a normal exit. Allocate a fresh inventory even if the next order repeats the same task ID.

For a new ADK or OpenAI implementation, wrap those two task tools with the installed SDK, invoke its real dispatcher and retain the same scoped endpoint. For Claude Agent SDK, bind those same tools to an in-process MCP server and restrict the agent to that server's task tools. Record actual discovery, revoke access at session end and pass the contract and timeout tests before adding a row to the qualified paths. Never silently fall back to Python when an SDK or a tool is missing.

### Evidence contract

[Runtime records](runtime.py) use `winnilab-runtime/1`. Keep them in the evaluator's private directory.

- **Identity** joins assignment, attempt, session, configuration and tool contract. Each compatibility path gets distinct identities.
- **Setup** records the scripted decision policy, prompt group and exact UTF-8 prompt digest, connector, SDK package version when used, model, memory scope, catalog, network and turn settings.
- **Discovery** marks each required tool listed, absent or unknown. The [availability audit](../availability/README.md) separately counts accepted calls. An unobserved listing leaves discovery unknown even if an invocation proves reach.
- **Events** use elapsed milliseconds. Array order breaks ties. Join invoke, accepted and observation by call ID and tool. The evaluator compares the returned payload to an independent service transcript. A service timeout reply differs from a provider timeout before the store was reached.
- **Final answer**, **usage** and **teardown** record the decision category, service and model calls, cost in cents and session closure. The **ledger** belongs only to the evaluator.

## Import app evidence without transcripts

Copy [manual.json](manual.json) and [manual-setup.json](manual-setup.json) to a private directory. Keep one roster row and one setup note per assignment. Preserve the five join fields. Use synthetic lowercase IDs for pinned app build, model, SDK, connector, settings and prompt references. Use `unknown` for unavailable details. Record memory as `fresh`, `shared` or `unknown`. A new side chat does not prove a fresh memory. Mark teardown as `closed`, `failed` or `unknown`. Use only the final answer categories `success`, `failure`, `uncertain`, `missing` or `unknown`.

Record only observed [session events](../availability/schema.json) in `manual.json`. For example, this catalog lacks lookup, an attempted checkout was rejected, then the provider timed out.

```json
[
  {"at_ms": 10, "kind": "discovery", "tools": ["checkout"]},
  {"at_ms": 30, "kind": "invoke", "tool": "checkout", "call_id": "call-1"},
  {"at_ms": 35, "kind": "rejected", "tool": "checkout", "call_id": "call-1"},
  {"at_ms": 900, "kind": "provider-timeout"}
]
```

Omit discovery if unavailable. Use an empty tool list only for a verified empty catalog. A missing session keeps its roster entry. Never include raw chats, access links, private identifiers or credentials. The importer echoes normalized evidence, so review it privately.

```sh
PYTHONPATH=src python3 -S -m labs.benchmark.pilot.runtime --manual labs/benchmark/pilot/manual.json labs/benchmark/pilot/manual-setup.json
```

The shipped example has shared memory and an unsupported claim of missing tools. Both tools remain unknown. Manual evidence retains invocation status and answer category. It cannot establish a service commit or reconstruct unrecorded replies, model usage or price.
