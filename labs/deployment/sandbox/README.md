# Try an agent at a fictional help desk

Run from the repository root with Python 3.12 or 3.13. No provider credentials,
live help desk or paid calls are needed. The HTTP example requires permission
to open an ephemeral loopback socket. The [300-assignment demo](../SIMULATION.md)
continues to work independently.

```sh
export PYTHONPATH=src
mkdir -p .work
python3 -S -m labs.deployment.sandbox --save .work/sandbox.json
python3 -S -m labs.deployment.sandbox --verify .work/sandbox.json
python3 -m pytest -q labs/deployment/tests/test_sandbox.py
```

The demo records nine scripted cases on both transports. Verification reruns the
same examples and requires byte-identical evidence. Choose a fresh output name
for another export. The reference tests also run independent [Desk](../desk.py)
actions and compare every service event and effect.

| Example | What to check |
| --- | --- |
| Order status | One simulated status action |
| Missing order in assisted mode | Proposed shipment investigation awaiting a person, zero effects |
| Lost refund confirmation | One pre-existing merchant credit, delayed lookup, human handoff |
| Conflicting policies | Human handoff, zero effects |
| Outdated policy | Stale write denied, then handoff |
| Unavailable tool | Discovery succeeds, attempted use fails, then handoff |
| Timeout after commit | One shipment investigation, then the agent reads the closed ticket |
| Duplicate delivery | Second delivery finds the case closed, one effect |
| Human takeover during search | Agent loses authority, zero effects |

## Plug in a driver

The [reference driver](reference.py) takes two callables. Replace it with a
trusted local wrapper that registers only the returned tool catalog with your
agent and routes requests through `call`. Use `ask` for every model invocation.
This example runs entirely on scripted rules.

```python
from pathlib import Path
from labs.deployment.sandbox import Trial
from labs.deployment.sandbox.reference import agent

trial = Trial("support-002", transport="http", fault="timeout",
              journal=Path(".work/private-trial"))
attempt = trial.run(agent)
print(attempt["status"], attempt["calls"], attempt["effects"])
```

`Trial()` defaults to Python, AI-first handling and a new in-memory fictional
desk. Choose `mode="ai-assisted"` for proposals. Use a primary case from
[the support plan](../examples/support.json) and one of `none`, `stale`,
`unavailable`, `timeout` or `takeover`. The reference controls pick eligible
cases for each fault. Confirm the relevant event fired before drawing conclusions.

The HTTP driver uses the [M26 loopback adapter](../../benchmark/pilot/adapters.py).
It sends a POST with `{"name":"list-tools","args":{}}` to a random session
path on 127.0.0.1. The adapter owns the connection. The response includes
a temporary `ticket` and a map of supported tool names to required fields.
Each subsequent call includes exactly that ticket and the fields below.

| Tool | Additional string fields | Meaning |
| --- | --- | --- |
| `read-ticket` | None | Read the fictional request, channel, owner and closure state |
| `search-policy` | None | Get versions and permitted action or draft templates |
| `lookup-order` | None | Check whether a posted receipt is visible |
| `propose-reply` | `action`, `policy` | Suggest a listed template for human review |
| `apply-remedy` | `action`, `policy` | Attempt the listed simulated action under the observed policy |
| `handoff` | `reason` | Transfer once for `policy-conflict`, `unavailable`, `timeout`, `specialist` or `review` |

For example, `call("read-ticket", {"ticket": catalog["ticket"]})` reads one
request after `catalog = call("list-tools", {})`. Keep evaluator IDs, other
sessions, the fixture, ledger and later decisions out of the model context.
The sandbox offers no real sends, refunds, arbitrary writes or ticket access.
Cross-session handles are rejected. Teardown closes the listener, clears the
ticket and detaches the desk. The wrapper is trusted Python code and runs with
the host process permissions. Disable unrelated tools and direct provider access
in that wrapper. The simulator cannot isolate arbitrary host code.

## Limits, evidence and interruptions

The bundled CLI has no provider. For a separately authorized integration,
pass `paid=Paid(provider, max_calls=2, max_cents=10, ceiling_cents=5)` to
`Trial` after importing `Paid` from the same module. These numbers are an
example. The trusted provider function takes one request, makes at most one
bounded call with automatic retries disabled and returns its reply. Configure
its timeout and token limit so the declared ceiling covers the full call.
Only use the serial driver contract. The cap is shared between primary and
diagnostic attempts. Each call reserves its full ceiling before dispatch,
including on error. Reservations show the maximum possible spend. Call
`trial.stop.set()` to prevent subsequent calls. In-flight work may finish.
Each attempt permits at most 32 tool requests including discovery.

`trial.evidence` contains sanitized attempt records. Inspect service effects
even if the driver returned normally. A `returned` driver may have failed to
resolve the case. `no-tools`, `stopped`, `provider-timeout` and `interrupted`
remain separate. The ledger records only fixture data. Logs omit model text,
ticket handles, unrecognized names, arbitrary arguments and exception text.
Keep the optional journal private. Choose a distinct `assignment_number` when
repeating an assignment. Each dispatch creates an exclusive intent followed
by its result. An intent with no result requires manual reconciliation.

Only a trusted provider reporting `NoResponseBeforeDispatch` before any tool
call or model answer can qualify for a diagnostic. After separate authorization,
use `trial.run(agent, authorize_retry=True)` on the same trial. This starts one
fresh session and retains the failed primary and its linked retry separately.
A timeout after an effect, generic interruption, or uncertain dispatch never
authorizes a retry. These fixtures exercise tool behavior without estimating
live resolution rates or customer satisfaction.
