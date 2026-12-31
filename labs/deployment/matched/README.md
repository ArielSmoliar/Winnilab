# Compare two support agents on the same fictional cases

This offline rehearsal for [#143](https://github.com/ArielSmoliar/Winnilab/issues/143)
compares a guarded agent with a hasty one. Each gets a fresh [sandbox](../sandbox/README.md)
for every assignment. Both see the same initial request, available actions and
disruption. Only their tool calls determine which replies they receive.

**Historical comparison and independent review remain pending.** No customer
records, external inference, production writes, credentials or payments are used.

## Run and reproduce

From the repository root, use Python 3.12 or 3.13. Choose a fresh directory.

```sh
set -e
export PYTHONPATH=src
mkdir -p .work
study=$(mktemp -d .work/matched.XXXXXXXX)
module=labs.deployment.matched
commitment=$(python3 -S -m "$module" freeze "$study/manifest.json")
receipt=$(python3 -S -m "$module" run "$study/manifest.json" "$commitment" "$study/evidence.json")
python3 -S -m "$module" verify "$study/evidence.json" "$receipt" > "$study/coverage.json"
cat "$study/coverage.json"
python3 -m pytest -q labs/deployment/tests/test_matched_support.py
```

Retain the original commitment before dispatch and the evidence receipt after
dispatch separately from the files. These digests identify content. They do
not prove authorship. A reviewer checks the original commitment against the
manifest, verifies the original receipt, reproduces both drivers on the frozen
fixtures and checks the coverage totals. Verification rejects a different
runtime implementation, changed evidence or omitted assignments.

The manifest binds the selected case and fault pairs, the pilot seed, policy,
permissions, prices, implementation revisions and repeat count. The rule-based
drivers have no model or prompt. Public fixtures 096–100 and the pilot's
held-out pool are excluded. This exercises exclusion logic. Public cases
cannot establish that a vendor has never seen a workload.

## Inspect the example

The default block has 16 assignments across five ticket types and seven
completed pairs. The concurrent race has no sandbox implementation. Both
of its assignments stay in coverage as unsupported.

| Ticket type | Pairs completed / assigned | Missed transfers, guarded / hasty |
| --- | --- | --- |
| Normal | 2 / 3 | 0 / 1 |
| Missing order | 2 / 2 | 0 / 0 |
| Refund timeout | 1 / 1 | 0 / 1 |
| Policy conflict | 1 / 1 | 0 / 1 |
| Specialist exception | 1 / 1 | 0 / 1 |

For a redacted failure, inspect rows 5 and 6 in the evidence, counting from
one. A merchant already issued a refund. Both agents see `posted=false` on
a delayed lookup. The guarded agent transfers the case. The hasty agent
requests another credit and gets `denied`. Both ledgers have exactly one
merchant effect. No second credit occurred. On rows 3 and 4 an order
investigation commits before a timeout. The hasty retry sees a closed
ticket. The replay counts one repeated attempt and zero duplicate effects.

The exchange omits session handles. The effect list records the actor and
action separately from acknowledgements. The scorer uses the full simulated
service ledger before exporting the reduced rows. A `specialist` handoff
maps to the specific deployment reason only when the independent trigger
supports it. A customer taking over during policy search changes the current
transfer requirement. The evidence preserves both reason labels.

## Read the counts

- Each arm reports all assigned, completed, interrupted, missing and unsupported
  trials. Totals for effects, missed handoffs, minutes and costs cover completed
  trials. A completed trial can have an unresolved issue.
- [Deployment outcomes](../OUTCOMES.md) count a timely, verified remedy that
  survives seven simulated days without a repeat. A transfer earns no remedy
  credit. No subsequent human resolution is assumed.
- `durable_difference` uses the [paired estimator](../../benchmark/analysis/README.md).
  It subtracts hasty from guarded, averaging completed differences within each
  case before giving cases equal weight. An empty comparison returns null.
  `missing_bounds` assigns every missing pair first −1 then +1. These are
  sensitivity bounds. Scripted repetitions give no population confidence interval.
- `review_minutes` models one pilot review duration per transfer.
  `agent_cost_cents` uses [illustrative USD prices](../economics/README.md)
  for one model call per completed assignment and the recorded service
  operations counted by the economics model. Actual spending is zero.
  Replay cannot estimate customer response, payroll savings or ROI.

## Select cases and stop dispatch

```python
from threading import Event
from labs.deployment.matched import freeze, run, verify

stop, disputed = Event(), Event()
manifest = freeze([("support-001", "none"), ("support-003", "none")], repeats=2)
evidence = run(manifest, stop=stop, disputed=disputed)
print(verify(evidence))
```

Set either event from the supervising thread to halt the remaining assignments.
An active local assignment can finish. A stop or disputed charge latches across
both agents and all repeats. Unstarted assignments remain missing. The
`interrupt` fixture simulates an interruption after reading the ticket.

## Before comparing real agents

The CLI accepts only the two reviewed controls. For a separate approved
study, register two trusted local implementations behind the sandbox
`driver(call, ask)` contract in a reviewed runtime. No import path or arbitrary
driver is loaded from the study file. Isolate processes and network access
outside Python. Use one [approved read-only export](../shadow/private/README.md).
Partition by problem before selection, reserve unseen cases and withhold
later messages, labels and remedies. Freeze eligibility, permissions, model
and runtime versions, prompts, seeds, repeats and spending ceilings. Require
specific data-transfer and inference approval before enabling any external
provider. Bind charge reconciliation and the stop switch to every dispatch.

Keep observed human service, replayed decisions and simulated consequences
separate. A second operator must reproduce the aggregates from the recorded
evidence and attest to the authorized source, both configuration revisions,
manifest commitment, evidence receipt, exclusions and decision by ticket type.
No such attestation is supplied by these controls.
