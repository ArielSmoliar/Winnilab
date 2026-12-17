# Authoring a Winnilab service component

A confirmation can disappear after a service has changed state. The agent observes a timeout in both cases. The simulator preserves the service ledger so you can tell whether repeating the request is safe.

[Port an ADK agent](tutorials/06-port-agent.md) · [Service implementations](../labs/portability/src/winnilab_lab/services.py) · [Contract tests](../labs/portability/tests/test_services.py)

## What executes

| Boundary | Responsibility | Evidence |
|---|---|---|
| Google ADK 1.28.0 | Real `Agent`, `App`, in-memory runner, session history, function dispatch and response | Normalized `exchanges` contain calls, results and the final marker |
| Model plugin | `before_model_callback` scripts one call and retries once only after seeing a timeout in ADK history | Local keys are `k-17` then `k-28`. Shared keys are both `k-17` |
| Tool plugin | `before_tool_callback` checks the mapped function and exact arguments, then substitutes the inventory response | The example tool raises if its original body is reached |
| Simulation | The existing [scheduler](../src/winnilab/engine.py) orders delivery, loss, timeout and recovery on a virtual clock | Inspect `events` by ID and `at_ms` |
| Inventory | A fresh in-memory service per run retains commitments across retries | Compare `ledger` with the caller’s `receipt` |

The failure is a fictional reconstruction of a lost acknowledgement. There is no live inference, real booking, production log, external storage or process crash. Service state persists through a retry within one run. A fresh run starts empty. This lab exercises one adapter and one synchronous tool shape. It does not establish general framework compatibility or measure model quality.

## Define the contract

Implement `ReservationService` with a zero-argument constructor. Keep all inventory state on that instance. The only input is a nonempty string request key.

| `reserve(key)` return | Required effect |
|---|---|
| `("commit", id)` | Allocate one resource under a previously unseen key |
| `("reuse", id)` | Return the original ID for a known key without allocating again |
| `("unavailable", None)` | Reject a new key when capacity is exhausted and leave holdings untouched |

`ledger()` returns a fresh list of `{"id": str, "key": str}` entries in allocation order. Check for known keys **before** rejecting new requests at capacity. Keep timing and retry decisions outside this component. The simulator converts the effect to `{"status": "confirmed" | "unavailable" | "timeout", "receipt": str | None}` for ADK.

## Try a third service in Python

After [installing the lab](tutorials/06-port-agent.md#run-the-real-adapter), save this as `lockers.py` and run `python lockers.py`. The registration is local to this process. Keep the browser’s two packaged services fixed.

```python
from winnilab_lab.adapter import execute
from winnilab_lab.services import SERVICES


class Lockers:
    def __init__(self):
        self.held = {}

    def reserve(self, key):
        if key in self.held:
            return "reuse", self.held[key]
        if len(self.held) == 3:
            return "unavailable", None
        code = f"L-{len(self.held) + 1}"
        self.held[key] = code
        return "commit", code

    def ledger(self):
        return [{"id": code, "key": key} for key, code in self.held.items()]


SERVICES["lockers"] = Lockers
for policy in ("local", "shared"):
    run = execute(service="lockers", policy=policy, fault="after")
    print(policy, run["status"], len(run["ledger"]), run["receipt"])
```

Expect `local fail 2 L-2` and `shared pass 1 L-1`. No scheduler or agent changes are needed. For an additional service, test exhaustion, repeated keys at capacity, no mutation on rejection and isolation between sessions. Try all three faults and assert the exact caller receipt as well as the ledger.

## Read the clock

| Virtual time | First response lost | First request lost |
|---|---|---|
| 0 ms | ADK dispatches the tool | Same |
| 10 ms | Inventory commits | Request disappears before the service sees it |
| 20 ms | Confirmation disappears | No reply exists |
| 100 ms | Caller times out | Same |
| 2,100 ms | ADK retry enters the simulation | Same |
| 2,110 ms | Inventory reuses, allocates or rejects | Inventory commits for the first time |
| 2,120 ms | Caller saves the returned ID or sees no capacity | Caller saves the first ID |

With no loss, the response arrives at 20 ms and cancels the timeout. **Attempts** count ADK dispatches. **Service calls** count arrivals. A passing outcome requires one ledger entry whose ID equals the receipt. The workshop is the counterexample to using the ledger count alone.

## Check reproducibility

The [lab trace](demos/m4-ferry.json) is a separate format from the v0.1 booking bundles. Random ADK IDs, wall times and raw prompts are excluded. The agent profile hashes the name, model label, static instruction, description and mapped function signature. It excludes the function body. The trace checksum covers the normalized report except `digest`. It detects changes and carries no proof of authorship. Review traces before sharing them.

Run `python labs/portability/verify_demo.py` to execute each combination twice and check the [results](demos/m4-results.md), example JSON and standalone HTML byte for byte. Use `--write` only after reviewing intended changes and reinstalling the lab. The browser runs preselected components only. Custom Python code is trusted and runs with local process permissions.

For development, install `pytest==9.0.3` and `playwright==1.60.0` into the lab environment, run `python -m playwright install chromium --only-shell` and then `python -m pytest -o pythonpath= -q labs/portability/tests`. The suite checks the installed packages, blocks outbound connections during adapter tests and opens the live and saved demos in Chromium.
