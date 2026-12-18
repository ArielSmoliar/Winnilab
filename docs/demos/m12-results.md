# Milestone 12 · Service Lab results

[Try the comparison](https://arielsmoliar.github.io/Winnilab/demos/m12.html) · [Tutorial 14](../tutorials/14-services.md) · [Example report](m12.json) · [Service definitions](../../labs/bring/services) · [CI](../../.github/workflows/bring.yml)

**12 of 12 HTTP and MCP pairs matched.** Each transport ran a separate local service. Switching from the camera counter to the library changed the initial inventory, tool names, arguments, reply fields and order. Both used the same Python engine.

| Service and order | Delivery | Retry on mismatch | Recover receipt |
|---|---|---|---|
| 1 camera from 4 | Normal | 3 left, pass | 3 left, pass |
| 1 camera from 4 | Lost reply | 2 left, fail | 3 left, pass |
| 1 camera from 4 | Stale read | 2 left, fail | 3 left, pass |
| 2 atlases from 8 | Normal | 6 left, pass | 6 left, pass |
| 2 atlases from 8 | Lost reply | 4 left, fail | 6 left, pass |
| 2 atlases from 8 | Stale read | 4 left, fail | 6 left, pass |

Each table cell under a policy covers two runs. Of **24 executions**, 16 passed and 8 exposed expected duplicate debits. Recovery passed 12 of 12. Transport agreement includes the observed tool calls and replies, ordered service events, fault activation, ledger, final state, checks and verdict. It does not imply the caller made the right decision.

## Inspect the evidence

In the [lost reply example](m12.json), open either `runs.http` or `runs.mcp`. Event E-2 commits R-1. E-3 hides the confirmation. E-6 finds R-1. E-9 commits R-2 on the retry. A receipt alone would miss that extra debit.

A separate [bike repair shop test](../../labs/bring/tests/test_service_contract.py) exercises renamed tools, an invalid quantity, a credit, a second order, a stale read of the first order and a fault scheduled for a call that never occurs. That last result is inconclusive. The beginner tutorial's downloaded tripod inventory also reproduced both outcomes, leaving 10 of 12 units on retry and 11 on recovery. These extra checks are outside the 24 demo runs.

## Reproduce

With Python 3.13 in a fresh environment at the repository root, install the optional lab. The verifier compares the saved artifacts byte for byte with fresh runs.

```sh
python -m pip install . './labs/bring[mcp]' pytest==9.0.3
python -m pytest -q -o pythonpath= labs/bring/tests/test_inventory.py labs/bring/tests/test_transports.py labs/bring/tests/test_service_contract.py
python labs/bring/verify_services.py
```

## Scope

HTTP uses a loopback port and MCP uses the Python SDK over standard input and output. Both expose the same configurable inventory behavior. The example caller uses deterministic Python policies. A lost reply produces a simulated timeout response. Each run models one fault. The browser replays saved comparisons and can generate new JSON definitions. Use the CLI for fresh execution or [connect your own client](../../labs/bring/TRANSPORTS.md).

The engine supports stock debits, credits and per-key lookups. Arbitrary service code, concurrent failure combinations and model quality are outside this comparison. Independent setup and adoption trials remain open. The [M12.1 test controls](m121-results.md) for coding agents are separate from these inventory tools.
