# Fork a user-defined scenario

Run an inventory scenario, reopen a decision point and change how a single order responds to an uncertain outcome. Use the [camera case](fork_cases/camera.json) for a lost reply or [library case](fork_cases/library.json) for a stale read. All services are local simulations.

## Run and compare

From a Winnilab checkout in a Python 3.13 virtual environment, run the following commands. Use a new filename for each output.

```sh
python -m pip install . ./labs/bring
winnilab-fork run labs/bring/fork_cases/camera.json -o original.local.json
winnilab-fork fork original.local.json --at kit-42:checked --policy recover -o repair.local.json
winnilab-fork compare original.local.json repair.local.json
winnilab-fork check repair.local.json
```

The original places two orders but commits three debits. The repair uses the first order's existing receipt and commits only two debits. The second order stays aligned by key even though its receipt number changes. The missing retry appears as `parent_only`. Reverse the comparison to see `branch_only`.

`verify` checks replay fidelity. `check` also reports the business verdict. A passing run must have exactly one matching debit and receipt per order and the expected final stock. Exit codes for `check` are 0 for pass, 1 for fail, 2 for invalid input, 3 for a fault that never fired and 4 for a stopped recording. A stopped run or fork saves the evidence and returns 4. A verified failure is still a failure.

## Define your case

Use `winnilab-fork init -o case.local.json` to create an editable starter. Add `--from-runner camera.json` to convert a [Test Runner case](RUNNER.md). Supply exactly six top-level fields.

| Field | Meaning |
|---|---|
| `service` | A [Service Lab inventory](services/README.md) with initial stock and tool definitions |
| `write`, `read` | A debit tool and lookup tool, each exposing a receipt in its reply mapping |
| `fault` | `null` for normal delivery or an object with `operation` (tool name), `attempt` (one-based tool invocation across all orders) and `kind` (`lost_reply` on debit or `stale_read` on lookup) |
| `orders` | One to ten objects with exactly `key`, `item`, `qty` and `policy`. Use unique keys of 1–64 ASCII letters, digits, underscores or hyphens. Request positive integer quantities covered by initial stock across all orders. |
| `recording` | `null` for no model call or one synthetic summary fixture as in [recorded.json](fork_cases/recorded.json) |

Orders execute sequentially. Each first sends a debit, looks up its order key, then applies the named policy.

- `retry` accepts matching nonempty receipts. Otherwise it sends one additional debit.
- `recover` uses the first receipt or the one from lookup. If both are missing, it retries once.
- `stop` keeps only the receipt returned directly by the first send. A lost confirmation leaves the caller with no receipt, even if the lookup found one.

A fault targeting a skipped call yields an inconclusive result when it never fires. Configure tests so the intended operation actually occurs.

## Supply a stateful Python policy

Register a trusted deterministic function in your own local Python process. No source code is loaded from the scenario. This example stores a count in the assistant's memory and uses the checkpoint to carry it into the second decision.

```python
import json
from pathlib import Path
from bring.forking import fork, run, verify
from bring.fork_cli import compare

def track(view):
    prior = view["memory"].get("reviewed", 0)
    action = "recover" if view["first"] or view["lookup"] else "stop"
    return {"decision": action, "memory": {"reviewed": prior + 1}}

case = json.loads(Path("labs/bring/fork_cases/camera.json").read_text())
case["orders"][1]["policy"] = "track"
registry = {"track": track}
parent = run(case, policies=registry)
child = fork(parent, "kit-42:checked", "track", policies=registry)
assert child["verdict"] == "pass"
assert child["checkpoints"]["kit-43:sent"]["agent"]["memory"] == {"reviewed": 1}
assert verify(child, policies=registry) == child
assert compare(parent, child, policies=registry)["matches_fresh"]
```

The callback receives a copy with `index` (zero-based), `order` (key, item and qty), `first` and `lookup` (receipt strings or null), prior `receipts`, `memory` and the recording `cursor`. The ledger and true stock are unavailable through this view. Return a built-in decision string to retain memory, or return a decision and replacement memory as above. Memory starts as an empty object. Use a JSON object up to 4,096 canonical UTF-8 bytes with safe integers and no floats. Policy names start with an ASCII letter and contain up to 64 letters, digits, hyphens or underscores. Built-in names are reserved.

Supply the same registry whenever you run, verify, compare or fork custom policies. Reproduction calls the functions again. Keep all persistent behavior in the explicit memory, avoid external side effects and use synthetic inputs only. The CLI supports the three built-in policies. This interface saves decision state, with no support for restoring arbitrary Python stacks, SDK sessions or remote services.

## Checkpoint and recording guarantees

Each order offers two checkpoints. `<key>:sent` follows the first debit and precedes lookup. `<key>:checked` follows lookup and precedes the policy decision. Each captures the agent view, service stock, ledger, history, invocation counters and fault status. A fork first verifies the complete parent by deterministic replay. It restores the selected checkpoint, changes only that pending order's policy and recomputes subsequent tool calls locally. Every branch is a standalone report. The comparison supplies both digests and aligns operations by order key and stage. Save the checkpoint name alongside your comparison when tracking provenance.

With a recording, the single model input is the ordered receipt list at the end of the run. The cursor is zero at both checkpoint stages because neither follows that call. The offline player requires a matching `model.summary` request. If any receipt changes, the run stops before using the fixture and reports paths such as `request.receipts[0]`. The resulting response is null. The original recording remains in the case for verification. No live model fallback is available.

Keep reports under 16 MiB. The SHA-256 digest covers the canonical JSON excluding the digest field. Verification recomputes the report including snapshots and compares exact canonical bytes. This checks consistency with the declared case. It cannot authenticate who supplied the case or detect a coherently replaced scenario. Reports include the original inputs, service history, model fixture and explicit agent memory. Review these before sharing.
